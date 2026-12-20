// 64-bit Windows, Unicode. The normal launcher starts Scene 2 directly.
// The companion also offers a native contact sheet with framing presets.
typedef unsigned short W;
typedef unsigned int U;
typedef unsigned long long Q;
typedef long long I;
typedef void *H;
typedef struct {U cb; W *reserved,*desktop,*title; U data[9]; H reserved2,in,out,err;} Startup;
typedef struct {H process,thread;U pid,tid;} Child;
extern U GetModuleFileNameW(H,W*,U);
extern U GetFileAttributesW(const W*);
extern int CreateProcessW(W*,W*,H,H,int,U,H,W*,Startup*,Child*);
extern int CloseHandle(H);
extern void ExitProcess(U);
extern short GetAsyncKeyState(int);
extern int MessageBoxW(H,const W*,const W*,U);
static W dir[32768],path[32768],cmd[32768];
static Startup si;
static Child pi;
static W *copy(W *d,const W *s){while(*s)*d++=*s++;*d=0;return d;}
#include "Take.h"
#ifdef CHAPTERS
#include "Chapters.h"
#endif

static int installed(const W *name){
 copy(copy(path,dir),name);
 U attr=GetFileAttributesW(path);
 return attr!=0xffffffff && !(attr&16);
}

void start(void){
 const W *angle=L"93",*mark=L"00:00";
 H lock=0;
 U result=0;
 U n=GetModuleFileNameW(0,dir,32768);
 if(!n || n>=32400)goto error;
 while(n && dir[n-1]!=92)--n;
 if(!n)goto error;
 dir[n]=0;
 si.cb=sizeof(si);
#ifndef CHAPTERS
 if(GetAsyncKeyState(16)&0x8000){
   if(!installed(L"Chapters.exe"))goto error;
   copy(copy(copy(cmd,L"\""),path),L"\"");
   if(!CreateProcessW(path,cmd,0,0,0,0,0,dir,&si,&pi))goto error;
   CloseHandle(pi.thread);CloseHandle(pi.process);ExitProcess(0);
 }
#endif
 // Use the actual scene binary. Its parent directory is for the game
 // libraries, while the working directory and the logs stay at the root.
 if(!installed(L"Scenes\\Content\\Paks\\Scenes-Windows.ucas") ||
    !installed(L"Scenes\\Content\\Paks\\Scenes-Windows_s1.ucas") ||
    !installed(L"Scenes\\Content\\Paks\\Scenes-Windows.utoc") ||
    !installed(L"Scenes\\Content\\Paks\\Scenes-Windows.pak"))goto missing;
 if(!installed(L"Scenes\\Binaries\\Win64\\Scenes-Win64-Shipping.exe"))goto error;
 lock=reserve();
 do{
#ifdef CHAPTERS
   if(!chapter())break;
   angle=lensValue[lens];
   mark=chapters[selection].mark;
#endif
   W *end=copy(copy(copy(cmd,L"\""),path),L"\" -Scene=2 -dx11 -fullscreen -nosplash -LookFov=");
   end=copy(end,angle);
#ifdef CHAPTERS
   if(selection)copy(copy(end,L" -StoryStart="),chapters[selection].time);
#endif
   beginTake();
   if(!CreateProcessW(path,cmd,0,0,0,0,0,dir,&si,&pi))goto error;
   CloseHandle(pi.thread);
   result=runTake(mark,angle);
   if(result && !archived && !readTake()){
      MessageBoxW(0,L"Не удалось начать сцену. Попробуйте разрешение экрана 1280×720 или выше. Проверьте поддержку DirectX 11 и убедитесь, что вы распаковали архив целиком.",L"Падение Луны",16);
   }
 }while(finish!=QUIT && !result);
 if(lock)CloseHandle(lock);
 ExitProcess(result);
missing:
 MessageBoxW(0,L"В папке Scenes\\Content\\Paks не хватает данных. Распакуйте полный архив или установите все три файла обновления вместе. Сохраните исходный Scenes-Windows.ucas.",L"Падение Луны",16);
 ExitProcess(1);
error:
 MessageBoxW(0,L"Не удалось открыть игру. Распакуйте архив целиком и оставьте папки Engine и Scenes рядом с Priliv.exe и Chapters.exe.",L"Падение Луны",16);
 ExitProcess(1);
}
