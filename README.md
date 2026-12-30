# Switch -> PS4 Static Recompiler (Starter Kit)

Esqueleto funcional minimo para levantar binarios ARM64 (`.bin` crudos o `.nro` homebrew) a codigo C y compilarlos tanto en **PC** como en **PS4 con GoldHEN** (generando `eboot.bin` para empaquetar luego con **PKG Tool** en la propia PS4).

## Estructura

```text
switch_ps4_recomp/
├── lifter/
│   └── arm64_to_c.py       # Lifter estatico ARM64 -> C
├── runtime/
│   ├── switch_rt.h         # CpuState + prototipos del runtime
│   ├── switch_rt.c         # Memoria guest, SVC basicas de Horizon OS, dispatch
│   ├── main.c              # Punto de entrada dual (PC / PS4)
│   └── recomp_out.c        # Generado por el lifter
└── Makefile                # Targets: `make pc` y `make ps4`
```

## 1. Probar en PC (rapido)

```bash
python3 lifter/arm64_to_c.py tu_programa.nro -o runtime/recomp_out.c
make pc
./build/switch_recomp_pc
```

## 2. Compilar `eboot.bin` para PS4 (OpenOrbis)

En Linux/WSL2 con `clang`, `ld.lld` y OpenOrbis PS4 Toolchain instalado:

```bash
export OO_PS4_TOOLCHAIN=/ruta/a/OpenOrbis-PS4-Toolchain
make ps4
```

Esto genera `build/eboot.bin` (formato FSELF).

## 3. Crear el `.pkg` en la PS4 con PKG Tool

Una vez tengas `build/eboot.bin`:

1. Prepara una carpeta con la estructura minima de aplicacion PS4:
   ```text
   mi_app/
   ├── eboot.bin              # El generado por `make ps4`
   └── sce_sys/
       ├── param.sfo          # TITLE_ID (ej. SWRC00001), TITLE, APP_VER=01.00
       └── icon0.png          # 512x512 PNG
   ```
   *(Si tienes un `romfs/` del homebrew/juego propio, copialo dentro de `mi_app/romfs/`.)*
2. En tu PS4 con GoldHEN, transfiere esa carpeta por FTP (puerto 2121) o USB a una ruta accesible (por ejemplo `/data/pkg_src/mi_app`).
3. Abre **PKG Tool** en la PS4, selecciona la carpeta `mi_app` y genera el `.pkg`.
4. Instala el `.pkg` generado desde **GoldHEN → Debug Settings → Package Installer**.

> **Nota sobre graficos y juegos comerciales:** Este kit cubre CPU basica (ARM64 -> C), memoria y llamadas `svc` iniciales. Para juegos graficos 2D/3D deberas añadir un backend sobre `libSceVideoOut` (framebuffer), **Piglet** (OpenGL ES) o **GNM/GNMX**, ademas de ampliar las instrucciones ARM64/NEON y los servicios IPC de Horizon OS.
