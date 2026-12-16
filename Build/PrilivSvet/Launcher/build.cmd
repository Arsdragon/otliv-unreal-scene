@echo off
rem Run from the MSYS2 MinGW64 toolchain command prompt.
cd /d "%~dp0"
windres -i icon.rc -o icon.o || exit /b 1
gcc -finput-charset=UTF-8 -Os -mwindows -ffreestanding -nostdlib -fno-stack-protector -Wl,--no-insert-timestamp,-e,start -o Priliv.exe Priliv.c icon.o -lkernel32 -luser32 || exit /b 1
windres -i frames.rc -o frames.o || exit /b 1
gcc -finput-charset=UTF-8 -Os -DCHAPTERS -mwindows -ffreestanding -nostdlib -fno-stack-protector -Wl,--no-insert-timestamp,-e,start -o Chapters.exe Priliv.c frames.o -lkernel32 -luser32 -lgdi32 -lgdiplus -lshlwapi || exit /b 1
