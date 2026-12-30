#include "switch_rt.h"

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef __ORBIS__
#include <orbis/libkernel.h>
#endif

void rt_log(const char *fmt, ...) {
    char buf[512];
    va_list args;
    va_start(args, fmt);
    vsnprintf(buf, sizeof(buf), fmt, args);
    va_end(args);

#ifdef __ORBIS__
    /* En PS4 con GoldHEN puedes redirigir esto a UDP/klog */
    sceKernelDebugOutText(0, buf);
#else
    fputs(buf, stdout);
#endif
}

int rt_init(CpuState *cpu, size_t mem_size) {
    memset(cpu, 0, sizeof(*cpu));
    cpu->mem = (uint8_t *)calloc(1, mem_size);
    if (!cpu->mem) {
        rt_log("[RT] Error reservando %zu bytes de memoria guest\n", mem_size);
        return -1;
    }
    cpu->mem_size = mem_size;
    cpu->sp = (uint64_t)(mem_size - 0x10000); /* Stack al final del bloque */
    cpu->running = 1;
    return 0;
}

void rt_destroy(CpuState *cpu) {
    if (cpu->mem) {
        free(cpu->mem);
        cpu->mem = NULL;
    }
    cpu->mem_size = 0;
    cpu->running = 0;
}

static inline int check_bounds(CpuState *cpu, uint64_t addr, size_t width) {
    if (addr + width > cpu->mem_size || addr + width < addr) {
        rt_log("[MEM] Acceso fuera de rango: 0x%llx (width=%zu)\n",
               (unsigned long long)addr, width);
        cpu->running = 0;
        return 0;
    }
    return 1;
}

uint32_t rt_read32(CpuState *cpu, uint64_t addr) {
    uint32_t val = 0;
    if (check_bounds(cpu, addr, 4)) {
        memcpy(&val, cpu->mem + addr, 4);
    }
    return val;
}

uint64_t rt_read64(CpuState *cpu, uint64_t addr) {
    uint64_t val = 0;
    if (check_bounds(cpu, addr, 8)) {
        memcpy(&val, cpu->mem + addr, 8);
    }
    return val;
}

void rt_write32(CpuState *cpu, uint64_t addr, uint32_t val) {
    if (check_bounds(cpu, addr, 4)) {
        memcpy(cpu->mem + addr, &val, 4);
    }
}

void rt_write64(CpuState *cpu, uint64_t addr, uint64_t val) {
    if (check_bounds(cpu, addr, 8)) {
        memcpy(cpu->mem + addr, &val, 8);
    }
}

void rt_set_flags_addsub(CpuState *cpu, uint64_t a, uint64_t b, int is_sub, int is_64) {
    if (is_64) {
        uint64_t res = is_sub ? (a - b) : (a + b);
        cpu->n = (uint8_t)((res >> 63) & 1);
        cpu->z = (uint8_t)(res == 0);
        cpu->c = (uint8_t)(is_sub ? (a >= b) : (res < a));
        cpu->v = (uint8_t)(is_sub ? (((a ^ b) & (a ^ res)) >> 63) & 1
                                  : ((~(a ^ b) & (a ^ res)) >> 63) & 1);
    } else {
        uint32_t a32 = (uint32_t)a;
        uint32_t b32 = (uint32_t)b;
        uint32_t res = is_sub ? (a32 - b32) : (a32 + b32);
        cpu->n = (uint8_t)((res >> 31) & 1);
        cpu->z = (uint8_t)(res == 0);
        cpu->c = (uint8_t)(is_sub ? (a32 >= b32) : (res < a32));
        cpu->v = (uint8_t)(is_sub ? (((a32 ^ b32) & (a32 ^ res)) >> 31) & 1
                                  : ((~(a32 ^ b32) & (a32 ^ res)) >> 31) & 1);
    }
}

void rt_dispatch(CpuState *cpu, uint64_t target) {
    for (size_t i = 0; g_recomp_table[i].fn != NULL; ++i) {
        if (g_recomp_table[i].guest_addr == target) {
            g_recomp_table[i].fn(cpu);
            return;
        }
    }
    rt_log("[DISPATCH] Funcion no recompilada en 0x%llx\n", (unsigned long long)target);
}

/* Llamadas de sistema basicas de Horizon OS (Switch) */
void rt_svc(CpuState *cpu, uint16_t imm) {
    switch (imm) {
        case 0x01: /* svcSetHeapSize */
            rt_log("[SVC 0x01] SetHeapSize req=0x%llx\n", (unsigned long long)cpu->x[1]);
            cpu->x[0] = 0;          /* Result OK */
            cpu->x[1] = 0x100000;   /* Base heap simulada */
            break;
        case 0x07: /* svcExitProcess */
            rt_log("[SVC 0x07] ExitProcess code=%llu\n", (unsigned long long)cpu->x[0]);
            cpu->exit_code = (int)cpu->x[0];
            cpu->running = 0;
            break;
        case 0x27: { /* svcOutputDebugString(const char *str, size_t size) */
            uint64_t addr = cpu->x[0];
            uint64_t size = cpu->x[1];
            if (size < 512 && check_bounds(cpu, addr, (size_t)size)) {
                rt_log("[GUEST] %.*s\n", (int)size, (const char *)(cpu->mem + addr));
            }
            cpu->x[0] = 0;
            break;
        }
        default:
            rt_log("[SVC 0x%02x] No implementado (x0=0x%llx x1=0x%llx)\n",
                   imm, (unsigned long long)cpu->x[0], (unsigned long long)cpu->x[1]);
            cpu->x[0] = 0;
            break;
    }
}

void rt_fallback_interp(CpuState *cpu, uint64_t pc, uint32_t insn) {
    (void)cpu;
    rt_log("[FALLBACK] PC=0x%llx INSN=0x%08x (sin levantar)\n",
           (unsigned long long)pc, insn);
}
