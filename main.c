#include "switch_rt.h"

#include <stdio.h>

extern void recomp_entry(CpuState *cpu);

int main(void) {
    CpuState cpu;
    rt_log("=== Switch -> PS4 Static Recomp Runtime ===\n");

    if (rt_init(&cpu, RT_MEM_SIZE) != 0) {
        return 1;
    }

    /* Invoca la funcion recompilada principal */
    recomp_entry(&cpu);

    rt_log("[DONE] x0=%llu (0x%llx) exit_code=%d\n",
           (unsigned long long)cpu.x[0],
           (unsigned long long)cpu.x[0],
           cpu.exit_code);

    rt_destroy(&cpu);
    return cpu.exit_code;
}
