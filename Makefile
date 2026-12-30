# Makefile dual: PC (gcc/clang) y PS4 (OpenOrbis PS4 Toolchain)
#
# Uso en PC:
#   make pc
#
# Uso en PS4 (requiere OO_PS4_TOOLCHAIN configurado):
#   make ps4
#   -> genera build/eboot.bin listo para empaquetar en PKG Tool / OrbisPubGen

CC_PC      ?= gcc
CFLAGS_PC  := -O2 -Wall -Wextra -Iruntime

TARGET_PS4 := build/eboot.bin
ELF_PS4    := build/recomp.elf
SRCS       := runtime/main.c runtime/switch_rt.c runtime/recomp_out.c

.PHONY: pc ps4 clean

pc:
	@mkdir -p build
	$(CC_PC) $(CFLAGS_PC) $(SRCS) -o build/switch_recomp_pc
	@echo "[OK] Binario PC generado: build/switch_recomp_pc"

ps4:
ifndef OO_PS4_TOOLCHAIN
	$(error OO_PS4_TOOLCHAIN no esta definido. Exporta la ruta de OpenOrbis SDK primero.)
endif
	@mkdir -p build
	clang --target=x86_64-pc-freebsd12-elf -fPIC -funwind-tables -O2 -D__ORBIS__ \
		-I$(OO_PS4_TOOLCHAIN)/include -Iruntime \
		-c runtime/main.c -o build/main.o
	clang --target=x86_64-pc-freebsd12-elf -fPIC -funwind-tables -O2 -D__ORBIS__ \
		-I$(OO_PS4_TOOLCHAIN)/include -Iruntime \
		-c runtime/switch_rt.c -o build/switch_rt.o
	clang --target=x86_64-pc-freebsd12-elf -fPIC -funwind-tables -O2 -D__ORBIS__ \
		-I$(OO_PS4_TOOLCHAIN)/include -Iruntime \
		-c runtime/recomp_out.c -o build/recomp_out.o
	ld.lld -m elf_x86_64 -pie --script $(OO_PS4_TOOLCHAIN)/link.x \
		-e _start $(OO_PS4_TOOLCHAIN)/lib/crt1.o \
		build/main.o build/switch_rt.o build/recomp_out.o \
		-L$(OO_PS4_TOOLCHAIN)/lib -lc -lkernel -lc++ \
		-o $(ELF_PS4)
	$(OO_PS4_TOOLCHAIN)/bin/linux/create-fself -in=$(ELF_PS4) --out=$(TARGET_PS4) --eboot=$(TARGET_PS4)
	@echo "[OK] EBOOT listo para PKG Tool / GoldHEN: $(TARGET_PS4)"

clean:
	rm -rf build
