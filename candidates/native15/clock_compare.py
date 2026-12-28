#!/usr/bin/env python3
"""Offline ESP32-C6 RV32 low_wait differential; not a hardware timing test.

Run: python3 clock_compare.py OLD.elf CANDIDATE.elf  (Unicorn, pyelftools).
Execute the linked code unchanged, modeling only PCR inputs and the cycle CSR.
"""
import sys
from itertools import product

import unicorn as uc
from elftools.elf.elffile import ELFFile
from unicorn import riscv_const as rv

if not __debug__:
    raise SystemExit("clock comparison requires Python assertions")

PCR = 0x60096000
SYSCLK = PCR + 0x110
CPU_FREQ = PCR + 0x118
STACK_TOP = 0x4087C000
RETURN = 0x40000000
START = 0xFFFFFF80  # even a 1 MHz clock wraps before the one-short sample


class Image:
    def __init__(self, path, *, reference):
        self.cpu = m = uc.Uc(uc.UC_ARCH_RISCV, uc.UC_MODE_RISCV32)
        with open(path, "rb") as fp:
            elf = ELFFile(fp)
            assert elf.elfclass == 32 and elf.little_endian
            assert elf["e_machine"] == "EM_RISCV" and elf["e_type"] == "ET_EXEC"
            table = elf.get_section_by_name(".symtab")
            assert table, "expected an unstripped ELF"
            waits, legacy = [], []
            for sym in table.iter_symbols():
                if sym.name.startswith("blood$lamps_lamps.low_wait$"):
                    waits.append(sym)
                elif sym.name == "esp_cpu_freq_mhz":
                    legacy.append(sym)
            assert len(waits) == 1, "expected one linked lamps.low_wait"
            assert len(legacy) == int(reference), "esp_cpu_freq_mhz must exist only in OLD"
            for sym in waits + legacy:
                assert sym["st_info"]["type"] == "STT_FUNC" and sym["st_size"]
                assert isinstance(sym["st_shndx"], int), "expected a defined function"
            for seg in elf.iter_segments():
                if seg["p_type"] == "PT_LOAD" and seg["p_flags"] & 1:
                    addr = seg["p_vaddr"]
                    base = addr & -4096
                    end = (addr + seg["p_filesz"] + 4095) & -4096
                    m.mem_map(base, end - base, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
                    m.mem_write(addr, seg.data())

        self.entry = waits[0]["st_value"]
        code = m.mem_read(self.entry, waits[0]["st_size"])
        # C6 csrr rd, 0x7e2; instructions can be halfword-aligned with RVC.
        for i in range(0, len(code) - 3, 2):
            word = int.from_bytes(code[i:i + 4], "little")
            if word & 0xFFFFF07F == 0x7E202073:
                pc = self.entry + i
                m.hook_add(uc.UC_HOOK_CODE, self.cycle, (word >> 7) & 31, begin=pc, end=pc)

        m.mem_map(PCR, 4096, uc.UC_PROT_READ)
        m.hook_add(uc.UC_HOOK_MEM_READ, self.read, begin=PCR, end=PCR + 4095)
        m.mem_map(STACK_TOP - 4096, 4096, uc.UC_PROT_READ | uc.UC_PROT_WRITE)
        m.mem_map(RETURN, 4096, uc.UC_PROT_EXEC)
        m.reg_write(rv.UC_RISCV_REG_SP, STACK_TOP)
        m.reg_write(rv.UC_RISCV_REG_RA, RETURN)
        self.initial = m.context_save()

    def read(self, m, access, addr, size, value, data):
        self.trace.append((addr, size))

    def cycle(self, m, pc, size, rd):
        sample = next(self.samples, None)
        assert size == 4 and rd and sample is not None, "unexpected cycle read"
        self.trace.append(sample)
        m.reg_write(rv.UC_RISCV_REG_X0 + rd, sample)
        m.reg_write(rv.UC_RISCV_REG_PC, pc + 4)

    def run(self, sysclk, cpu_freq, samples):
        m = self.cpu
        m.context_restore(self.initial)
        m.mem_write(SYSCLK, sysclk.to_bytes(4, "little"))
        m.mem_write(CPU_FREQ, cpu_freq.to_bytes(4, "little"))
        self.samples, self.trace = iter(samples), []
        m.emu_start(self.entry, RETURN, count=512)
        assert m.reg_read(rv.UC_RISCV_REG_PC) == RETURN, "low_wait did not return"
        return m.reg_read(rv.UC_RISCV_REG_A0), self.trace


def compare(old, candidate):
    for selector, force, divider in product(range(4), range(2), range(256)):
        other = divider ^ 0xFF  # a wrong-byte read must not see the same divider
        high, low = (divider, other) if selector == 1 else (other, divider)
        freq = (force << 16) | (high << 8) | low
        mhz = (160 if selector == 1 else 40) // (divider + 1)
        if selector == 1 and force and divider == 0:
            mhz = 120
        end = (START + 280 * mhz) & 0xFFFFFFFF
        samples = (START, end - 1, end) if mhz else ()
        expected = (int(mhz != 0), [(SYSCLK, 4), (CPU_FREQ, 4), *samples])
        before = old.run(selector << 16, freq, samples)
        after = candidate.run(selector << 16, freq, samples)
        assert before == after == expected, (selector, force, divider, before, after, expected)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python3 clock_compare.py OLD.elf CANDIDATE.elf")
    compare(Image(sys.argv[1], reference=True), Image(sys.argv[2], reference=False))
    print("PASS: 2048 simulated clock cases; PCR reads, low_wait result and cycle reads match")
