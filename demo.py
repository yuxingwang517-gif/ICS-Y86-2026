"""现场重跑 asum.yo。终端显示控制流，浏览器可以逐条查看本次运行。"""
import argparse
import inspect
import io
import json
import webbrowser
from contextlib import redirect_stdout
from pathlib import Path

from cpu import Y86Simulator, HLT

ROOT = Path(__file__).resolve().parent
STAGES = ("fetch", "decode", "execute", "memory_stage", "write_back", "update_pc")


class DemoCPU(Y86Simulator):
    def __init__(self):
        super().__init__()
        self.steps = []

    def dump_state(self):
        super().dump_state()
        # 只观察原主循环在每条指令后记录的状态，不重新实现任何指令。
        pc = self.steps[-1]["next"] if self.steps else 0
        self.steps.append(dict(pc=pc, next=self.PC, status=self.STAT,
                               cc=dict(self.CC), reg=self.trace[-1]["REG"],
                               **{k: getattr(self, k) for k in
                                  ("valA", "valB", "valC", "valP", "valE", "valM", "Cnd")}))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "asum.html")
    args = parser.parse_args()
    cpu = DemoCPU()
    program = ROOT / "test" / "asum.yo"
    with program.open(encoding="utf-8") as src:
        cpu.load_program(src)
    with redirect_stdout(io.StringIO()):
        cpu.run()
    code = {}
    for line in program.read_text(encoding="utf-8").splitlines():
        address, _, data = line.partition("|")[0].partition(":")
        if data.strip():
            asm = line.partition("|")[2].split("#")[0].split(":")[-1]
            code[int(address, 16)] = " ".join(asm.split())
    print("asum.yo    PC     instruction     next    rsi  ZF    rsp")
    for n, s in enumerate(cpu.steps, 1):
        asm = code[s["pc"]]
        s["asm"] = asm
        if asm.startswith(("call", "ret", "j", "halt")):
            print(f'{n:2}       {s["pc"]:#05x}   {asm:14}  {s["next"]:#05x}'
                  f'    {s["reg"]["rsi"]}   {s["cc"]["ZF"]}   {s["reg"]["rsp"]:#05x}')
    print(f"steps={len(cpu.steps)}  %rax={cpu.REG[0]:#x}  STAT={cpu.STAT}")
    if cpu.STAT != HLT:
        raise RuntimeError("asum.yo 未正常停机")

    methods = [inspect.getsource(getattr(Y86Simulator, name)) for name in STAGES]
    page = (ROOT / "viewer.html.in").read_text(encoding="utf-8")
    payload = json.dumps([cpu.steps, methods], ensure_ascii=False).replace("<", r"\u003c")
    args.output.write_text(page.replace("/*TRACE*/null", payload), encoding="utf-8")
    if not args.no_open:
        webbrowser.open(args.output.resolve().as_uri())


if __name__ == "__main__":
    main()
