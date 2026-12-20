#!/bin/bash
# Linux x86-64, GCC with the Microsoft ABI and the MinGW-w64 binutils.
set -eu
cd "$(dirname "$0")"
M=x86_64-w64-mingw32
mkdir -p obj
imports(){
 name=$1
 shift
 printf '%s\n' EXPORTS "$@" >obj/$name.def
 $M-dlltool --dllname $name.dll --def obj/$name.def --output-lib obj/$name.a
}
imports kernel32 GetModuleHandleW FindResourceW LoadResource LockResource SizeofResource GetModuleFileNameW GetFileAttributesW CreateProcessW CloseHandle ExitProcess GetLocalTime CreateMutexW GetLastError WaitForSingleObject GetExitCodeProcess GetFileAttributesExW CreateFileW ReadFile CopyFileW CreateDirectoryW
imports user32 LoadCursorW LoadIconW SetProcessDPIAware SystemParametersInfoW AdjustWindowRect GetDC ReleaseDC RegisterClassW CreateWindowExW DestroyWindow ShowWindow UpdateWindow SetForegroundWindow GetMessageW TranslateMessage DispatchMessageW DefWindowProcW PostQuitMessage BeginPaint EndPaint InvalidateRect FillRect DrawTextW DrawIconEx GetAsyncKeyState MessageBoxW FindWindowExW GetWindowThreadProcessId IsWindowVisible PostMessageW
imports gdi32 GetDeviceCaps GetStockObject SelectObject SetTextColor SetBkMode SetDCBrushColor CreateFontW CreateCompatibleBitmap CreateCompatibleDC DeleteDC DeleteObject BitBlt
imports gdiplus GdiplusStartup GdiplusShutdown GdipLoadImageFromStream GdipDisposeImage GdipCreateFromHDC GdipDeleteGraphics GdipSetInterpolationMode GdipGetImageWidth GdipGetImageHeight GdipDrawImageRectRectI
imports shlwapi SHCreateMemStream
build(){
 app=$1
 rc=$2
 shift 2
gcc $* -Os -Wall -mabi=ms -mno-red-zone -fshort-wchar -ffreestanding -fno-stack-protector -fno-ident -fno-asynchronous-unwind-tables -fno-unwind-tables -fno-pie -mcmodel=small -S Priliv.c -o obj/Priliv.s
sed -E '/^[[:space:]]*\.(type|size|local|file|section[[:space:]]+\.note)/d;s/^\s*\.section\s+\.rodata.*/ .section .rdata,"dr"/;s/,([0-9]+),[0-9]+$/,\1/;s/\.align[[:space:]]+([0-9]+)/.balign \1/' obj/Priliv.s >obj/win.s
$M-as obj/win.s -o obj/win.o
$M-windres --preprocessor=cat --preprocessor-arg= --input-format=rc -O coff -i $rc -o obj/icon.o
$M-ld -s --no-insert-timestamp --image-base 0x400000 --subsystem windows --dynamicbase --nxcompat -e start -o "$app.exe" obj/win.o obj/icon.o obj/*.a
 }
build Priliv icon.rc
build Chapters frames.rc -DCHAPTERS
