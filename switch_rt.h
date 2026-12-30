#ifndef SWITCH_RT_H
#define SWITCH_RT_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define RT_MEM_SIZE (64U * 1024U * 1024U) /* 64 MB iniciales (ajustable en PS4) */

typedef struct {
    uint64_t x[31];       /* x0 - x30 */
    uint64_t sp;          /* Stack pointer */
    uint64_t pc;          /* Program counter */
    uint8_t n, z, c, v;   /* Banderas NZCV */
    uint8_t *mem;         /* Memoria guest contigua */
    size_t mem_size;
    int running;
    int exit_code;
} CpuState;

typedef void (*RecompFunc)(CpuState *cpu);

typedef struct {
    uint64_t guest_addr;
    RecompFunc fn;
} RecompFuncEntry;

extern const RecompFuncEntry g_recomp_table[];

/* Inicializacion y limpieza */
int rt_init(CpuState *cpu, size_t mem_size);
void rt_destroy(CpuState *cpu);

/* Acceso a memoria guest */
uint32_t rt_read32(CpuState *cpu, uint64_t addr);
uint64_t rt_read64(CpuState *cpu, uint64_t addr);
void rt_write32(CpuState *cpu, uint64_t addr, uint32_t val);
void rt_write64(CpuState *cpu, uint64_t addr, uint64_t val);

/* Banderas y control de flujo */
void rt_set_flags_addsub(CpuState *cpu, uint64_t a, uint64_t b, int is_sub, int is_64);
void rt_dispatch(CpuState *cpu, uint64_t target);
void rt_svc(CpuState *cpu, uint16_t imm);
void rt_fallback_interp(CpuState *cpu, uint64_t pc, uint32_t insn);

/* Logging multiplataforma (PC stdout / PS4 UDP o consola) */
void rt_log(const char *fmt, ...);

#ifdef __cplusplus
}
#endif

#endif /* SWITCH_RT_H */
