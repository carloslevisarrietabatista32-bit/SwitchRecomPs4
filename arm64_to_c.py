#!/usr/bin/env python3
"""
arm64_to_c.py - Lifter estatico ARM64 -> C (esqueleto inicial)

Soporta:
  - Binarios crudos (.bin) o archivos homebrew Nintendo Switch (.nro)
  - Decodificacion basica AArch64:
      NOP, RET, B, BL, BR, BLR, CBZ, CBNZ,
      ADD/SUB (inmediato y registro),
      MOVZ, MOVN, MOVK,
      LDR/STR (unsigned immediate 32/64 bits),
      SVC (llamadas al sistema Horizon OS)
  - Cualquier instruccion no soportada genera un hook a rt_fallback_interp()
    para registrar la direccion y completar despues el decodificador.
"""

import argparse
import struct
import sys
from pathlib import Path


def sign_extend(val: int, bits: int) -> int:
    sign_bit = 1 << (bits - 1)
    return (val & (sign_bit - 1)) - (val & sign_bit)


def reg_name(idx: int, is_64: bool = True, allow_sp: bool = False) -> str:
    if idx == 31:
        return "cpu->sp" if allow_sp else "0ULL"
    if is_64:
        return f"cpu->x[{idx}]"
    return f"((uint32_t)cpu->x[{idx}])"


def write_reg(idx: int, expr: str, is_64: bool = True, allow_sp: bool = False) -> str:
    if idx == 31:
        if allow_sp:
            return f"cpu->sp = (uint64_t)({expr});"
        return f"(void)({expr});"
    if is_64:
        return f"cpu->x[{idx}] = (uint64_t)({expr});"
    return f"cpu->x[{idx}] = (uint64_t)(uint32_t)({expr});"


def parse_nro(data: bytes) -> tuple[bytes, int]:
    """Extrae el segmento de codigo ejecutable (.text) de un NRO si tiene cabecera NRO0."""
    if len(data) >= 0x80 and data[0x10:0x14] == b"NRO0":
        text_off, text_size = struct.unpack_from("<II", data, 0x20)
        print(f"[NRO] Detectado NRO0: .text offset=0x{text_off:x} size=0x{text_size:x}")
        return data[text_off : text_off + text_size], 0x0
    print("[RAW] Sin cabecera NRO0, tratando entrada como codigo ARM64 crudo.")
    return data, 0x0


def lift_instruction(insn: int, pc: int, targets: set[int]) -> str:
    # NOP (0xD503201F)
    if insn == 0xD503201F:
        return "/* nop */"

    # RET (Rn)
    if (insn & 0xFFFFFC1F) == 0xD65F0000:
        rn = (insn >> 5) & 0x1F
        return f"cpu->pc = {reg_name(rn, True, False)}; return;"

    # BR Rn
    if (insn & 0xFFFFFC1F) == 0xD61F0000:
        rn = (insn >> 5) & 0x1F
        return f"cpu->pc = {reg_name(rn, True, False)}; rt_dispatch(cpu, cpu->pc); return;"

    # BLR Rn
    if (insn & 0xFFFFFC1F) == 0xD63F0000:
        rn = (insn >> 5) & 0x1F
        return (
            f"cpu->x[30] = 0x{pc + 4:x}ULL; "
            f"rt_dispatch(cpu, {reg_name(rn, True, False)});"
        )

    # B imm26 / BL imm26
    top6 = (insn >> 26) & 0x3F
    if top6 in (0b000101, 0b100101):
        imm26 = sign_extend(insn & 0x03FFFFFF, 26) << 2
        target = pc + imm26
        targets.add(target)
        if top6 == 0b000101:
            return f"goto L_{target:08x}; /* B 0x{target:x} */"
        return f"cpu->x[30] = 0x{pc + 4:x}ULL; rt_dispatch(cpu, 0x{target:x}ULL); /* BL */"

    # CBZ / CBNZ
    if (insn & 0x7E000000) == 0x34000000:
        is_64 = bool((insn >> 31) & 1)
        is_nz = bool((insn >> 24) & 1)
        imm19 = sign_extend((insn >> 5) & 0x7FFFF, 19) << 2
        rt = insn & 0x1F
        target = pc + imm19
        targets.add(target)
        op = "!=" if is_nz else "=="
        return f"if ({reg_name(rt, is_64)} {op} 0) goto L_{target:08x};"

    # SVC #imm16
    if (insn & 0xFFE0001F) == 0xD4000001:
        imm16 = (insn >> 5) & 0xFFFF
        return f"rt_svc(cpu, 0x{imm16:x});"

    # MOVZ / MOVN / MOVK (wide immediate)
    if (insn & 0x1F800000) == 0x12800000:
        is_64 = bool((insn >> 31) & 1)
        opc = (insn >> 29) & 0x3
        hw = (insn >> 21) & 0x3
        imm16 = (insn >> 5) & 0xFFFF
        rd = insn & 0x1F
        shift = hw * 16
        val = imm16 << shift
        if opc == 0b10:  # MOVZ
            return write_reg(rd, f"0x{val:x}ULL", is_64)
        if opc == 0b00:  # MOVN
            mask = (1 << (64 if is_64 else 32)) - 1
            return write_reg(rd, f"0x{(~val) & mask:x}ULL", is_64)
        if opc == 0b11:  # MOVK
            mask = ~(0xFFFF << shift) & 0xFFFFFFFFFFFFFFFF
            cur = reg_name(rd, is_64)
            return write_reg(rd, f"({cur} & 0x{mask:x}ULL) | 0x{val:x}ULL", is_64)

    # ADD / SUB (immediate)
    if (insn & 0x1F000000) == 0x11000000:
        is_64 = bool((insn >> 31) & 1)
        is_sub = bool((insn >> 30) & 1)
        set_flags = bool((insn >> 29) & 1)
        sh = (insn >> 22) & 1
        imm12 = ((insn >> 10) & 0xFFF) << (12 if sh else 0)
        rn = (insn >> 5) & 0x1F
        rd = insn & 0x1F
        op = "-" if is_sub else "+"
        expr = f"{reg_name(rn, is_64, True)} {op} 0x{imm12:x}ULL"
        if set_flags:
            return f"rt_set_flags_addsub(cpu, {reg_name(rn, is_64, True)}, 0x{imm12:x}ULL, {int(is_sub)}, {int(is_64)}); {write_reg(rd, expr, is_64, False)}"
        return write_reg(rd, expr, is_64, True)

    # ADD / SUB (shifted register, shift=0 simplificado)
    if (insn & 0x1F200000) == 0x0B000000:
        is_64 = bool((insn >> 31) & 1)
        is_sub = bool((insn >> 30) & 1)
        set_flags = bool((insn >> 29) & 1)
        rm = (insn >> 16) & 0x1F
        rn = (insn >> 5) & 0x1F
        rd = insn & 0x1F
        op = "-" if is_sub else "+"
        expr = f"{reg_name(rn, is_64)} {op} {reg_name(rm, is_64)}"
        if set_flags:
            return f"rt_set_flags_addsub(cpu, {reg_name(rn, is_64)}, {reg_name(rm, is_64)}, {int(is_sub)}, {int(is_64)}); {write_reg(rd, expr, is_64)}"
        return write_reg(rd, expr, is_64)

    # LDR / STR (unsigned immediate 32/64 bit)
    if (insn & 0x3B000000) == 0x39000000:
        size = (insn >> 30) & 0x3
        opc = (insn >> 22) & 0x3
        imm12 = (insn >> 10) & 0xFFF
        rn = (insn >> 5) & 0x1F
        rt = insn & 0x1F
        if size in (2, 3) and opc in (0, 1):
            offset = imm12 << size
            addr = f"{reg_name(rn, True, True)} + 0x{offset:x}ULL"
            if size == 3:  # 64-bit
                if opc == 1:
                    return write_reg(rt, f"rt_read64(cpu, {addr})", True)
                return f"rt_write64(cpu, {addr}, {reg_name(rt, True)});"
            else:  # 32-bit
                if opc == 1:
                    return write_reg(rt, f"rt_read32(cpu, {addr})", False)
                return f"rt_write32(cpu, {addr}, (uint32_t){reg_name(rt, False)});"

    # Instruccion aun no implementada -> hook a interprete / log
    return f"rt_fallback_interp(cpu, 0x{pc:x}ULL, 0x{insn:08x}U);"


def generate_c(code: bytes, base_addr: int, func_name: str = "recomp_entry") -> str:
    n_insns = len(code) // 4
    targets: set[int] = set()
    lines: list[tuple[int, str]] = []

    for i in range(n_insns):
        pc = base_addr + i * 4
        (insn,) = struct.unpack_from("<I", code, i * 4)
        stmt = lift_instruction(insn, pc, targets)
        lines.append((pc, stmt))

    out = [
        "/* Generado automaticamente por arm64_to_c.py */",
        '#include "switch_rt.h"',
        "",
        f"void {func_name}(CpuState *cpu) {{",
    ]
    for pc, stmt in lines:
        if pc in targets:
            out.append(f"L_{pc:08x}:;")
        out.append(f"    /* 0x{pc:08x} */ {stmt}")
    out.append("}")
    out.append("")
    out.append("const RecompFuncEntry g_recomp_table[] = {")
    out.append(f"    {{ 0x{base_addr:08x}ULL, {func_name} }},")
    out.append("    { 0ULL, NULL }")
    out.append("};")
    out.append("")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description="Lifter estatico ARM64 -> C (Switch -> PS4/PC)")
    parser.add_argument("input", help="Ruta al binario .nro o .bin ARM64")
    parser.add_argument("-o", "--output", default="runtime/recomp_out.c", help="Archivo C de salida")
    parser.add_argument("--base", default="0x0", help="Direccion base en hexadecimal (ej. 0x0)")
    args = parser.parse_args()

    in_path = Path(args.input)
    if not in_path.is_file():
        print(f"Error: no existe el archivo {in_path}", file=sys.stderr)
        return 1

    raw = in_path.read_bytes()
    code, detected_base = parse_nro(raw)
    base_addr = int(args.base, 16) if args.base != "0x0" else detected_base

    c_src = generate_c(code, base_addr)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(c_src, encoding="utf-8")
    print(f"[OK] Generado {out_path} ({len(code)//4} instrucciones ARM64)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
