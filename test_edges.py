"""补充课程样例之外的边界检查。运行 python -m unittest test_edges。"""
import io
import unittest
from contextlib import redirect_stdout

from cpu import Y86Simulator, RAX, RBX, RSP, HLT, INS, ADR


class EdgeTests(unittest.TestCase):
    def start(self, code, size=64):
        cpu = Y86Simulator(size)
        cpu.load_program(io.StringIO("0x000: " + code))
        return cpu

    def run_cpu(self, cpu):
        with redirect_stdout(io.StringIO()):
            cpu.run()
        return cpu

    def test_first_instruction(self):
        cpu = self.start("30f40002000000000000")
        cpu.fetch()
        self.assertEqual((cpu.icode, cpu.rB, cpu.valC, cpu.valP), (3, RSP, 512, 10))

    def test_bad_fetch(self):
        for code, size, expected in [("ff", 8, INS), ("30f4", 8, ADR), ("00", 8, HLT)]:
            cpu = self.start(code, size)
            cpu.fetch()
            self.assertEqual(cpu.STAT, expected)

    def test_stack_collision(self):
        cpu = self.start("b04f00")
        cpu.REG[RSP] = 32
        cpu.write_mem(32, 8, 0xabcd)
        self.assertEqual(self.run_cpu(cpu).REG[RSP], 0xabcd)

    def test_bad_push_still_writes_rsp(self):
        cpu = self.start("a00f00")
        before = cpu.memory[:]
        self.run_cpu(cpu)
        self.assertEqual((cpu.STAT, cpu.PC, cpu.to_signed64(cpu.REG[RSP])), (ADR, 0, -8))
        self.assertEqual(cpu.memory, before)

    def test_bad_load_returns_zero(self):
        cpu = self.start("5003ffffffffffffffff00")
        cpu.REG[RAX] = 42
        self.run_cpu(cpu)
        self.assertEqual((cpu.STAT, cpu.PC, cpu.REG[RAX]), (ADR, 0, 0))

    def test_overflow_and_signed_comparison(self):
        # addq %rax,%rbx 后结果为最小负数，SF 和 OF 同时为 1。
        cpu = self.start("6003223000")
        cpu.REG[RAX] = 1
        cpu.REG[RBX] = (1 << 63) - 1
        self.run_cpu(cpu)
        self.assertEqual(cpu.CC, {"ZF": 0, "SF": 1, "OF": 1})
        self.assertEqual(cpu.REG[RAX], 1)  # cmovl 不成立

    def test_sub_overflow(self):
        cpu = self.start("610300")
        cpu.REG[RAX] = 1
        cpu.REG[RBX] = 1 << 63
        self.run_cpu(cpu)
        self.assertEqual(cpu.REG[RBX], (1 << 63) - 1)
        self.assertEqual(cpu.CC, {"ZF": 0, "SF": 0, "OF": 1})

    def test_negative_displacement(self):
        cpu = self.start("4003f8ffffffffffffff00")
        cpu.REG[RBX], cpu.REG[RAX] = 48, 0x1234
        self.run_cpu(cpu)
        self.assertEqual(cpu.read_mem(40, 8), 0x1234)


if __name__ == "__main__":
    unittest.main()
