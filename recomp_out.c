/* Generado automaticamente por arm64_to_c.py */
#include "switch_rt.h"

void recomp_entry(CpuState *cpu) {
    /* 0x00000000 */ cpu->x[0] = (uint64_t)(0xaULL);
    /* 0x00000004 */ cpu->x[1] = (uint64_t)(0x20ULL);
    /* 0x00000008 */ cpu->x[0] = (uint64_t)(cpu->x[0] + cpu->x[1]);
    /* 0x0000000c */ rt_svc(cpu, 0x7);
    /* 0x00000010 */ cpu->pc = cpu->x[30]; return;
}

const RecompFuncEntry g_recomp_table[] = {
    { 0x00000000ULL, recomp_entry },
    { 0ULL, NULL }
};
