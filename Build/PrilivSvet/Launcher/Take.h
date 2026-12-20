// The shipping game owns the story clock. Keep its last log in place and
// archive one copy per run. Never use the desktop clock to infer the cut.
typedef struct {U low,high;} FileTime;
typedef struct {U flags; FileTime created,accessed,written; U high,low;} Attributes;
typedef struct {W year,month,weekday,day,hour,minute,second,ms;} Calendar;
extern void GetLocalTime(Calendar*);
extern H CreateMutexW(H,int,const W*);
extern U GetLastError(void);
extern U WaitForSingleObject(H,U);
extern int GetExitCodeProcess(H,U*);
extern int GetFileAttributesExW(const W*,U,Attributes*);
extern H CreateFileW(const W*,U,U,H,U,U,H);
extern int ReadFile(H,void*,U,U*,H);
extern int CopyFileW(const W*,const W*,int);
extern int CreateDirectoryW(const W*,H);
extern H FindWindowExW(H,H,const W*,const W*);
extern U GetWindowThreadProcessId(H,U*);
extern int IsWindowVisible(H);
extern int PostMessageW(H,U,Q,I);
enum {BACK,QUIT,HOLD,WAITING=258};
#ifdef CHAPTERS
static int finish=BACK;
#else
static const int finish=QUIT;
#endif
static int archived;
static W logPath[32768],takePath[32768];
static Calendar startTime;
static Attributes previous;
static int hadLog;
static char logData[131072];

// Prevent two launchers from writing the same story log concurrently.
// A different installation can play independently.
static H reserve(void){
 W name[64],*s=copy(name,L"Local\\PrilivHorizon-");
 Q key=14695981039346656037ull;
 for(const W *p=dir;*p;p++){
   W c=*p;
   if(c>='a'&&c<='z')c-=32;
   key=(key^c)*1099511628211ull;
 }
 for(int i=0;i<16;i++){*s++=L"0123456789abcdef"[key&15];key>>=4;}
 *s=0;
 H lock=CreateMutexW(0,0,name);
 if(lock && GetLastError()==183){
   CloseHandle(lock);
   MessageBoxW(0,L"В этой папке уже запущена сцена. Завершите текущий дубль, чтобы начать следующий.",L"Падение Луны",64);
   ExitProcess(0);
 }
 return lock;
}
static int logInfo(Attributes *a){
 return GetFileAttributesExW(logPath,0,a) && !(a->flags & (16|1024));
}
static void beginTake(void){
 copy(copy(logPath,dir),L"priliv_log.txt");
 hadLog=logInfo(&previous);
 GetLocalTime(&startTime);
 archived=0;
}
static int matches(const char *p,const char *end,const char *pattern){
 while(*pattern){
   if(p==end||*p++!=*pattern++)return 0;
 }
 return 1;
}
// 0 = stale / missing, 1 = started, 2 = the final fade has completed.
static int readTake(void){
 Attributes a;
 if(!logInfo(&a)||a.high||a.low>sizeof(logData)||!a.low)return 0;
 if(hadLog && a.written.low==previous.written.low && a.written.high==previous.written.high &&
    a.low==previous.low && a.high==previous.high)return 0;
 H file=CreateFileW(logPath,0x80000000u,7,0,3,0,0);
 if(file==(H)(I)-1)return 0;
 U count=0;
 int ok=ReadFile(file,logData,a.low,&count,0);
 CloseHandle(file);
 if(!ok||!count)return 0;
 const char *end=logData+count;
 if(!matches(logData,end,"Priliv draft 1\r\nvideo: "))return 0;
 int valid=0;
 for(const char *p=logData;p<end;p++){
   if(*p!=' ')continue;
   if(!valid && matches(p,end,"  sound: 12 loops, 81 events, 16 lines,"))valid=1;
   if(valid && matches(p,end," 690.0  phase: end\r\n"))return 2;
 }
 return valid;
}
static W *digits(W *out,U value,U length){
 W *after=out+length;
 while(length){out[--length]='0'+value%10;value/=10;}
 return after;
}
static void saveTake(const W *mark,const W *angle){
 W *s=copy(copy(takePath,dir),L"Takes");
 CreateDirectoryW(takePath,0);
 U flags=GetFileAttributesW(takePath);
 if((flags & (16|1024))!=16)return;
 Calendar *c=&startTime;
 *s++='\\';s=digits(s,c->year,4);*s++='-';s=digits(s,c->month,2);*s++='-';s=digits(s,c->day,2);
 *s++='_';s=digits(s,c->hour,2);*s++='-';s=digits(s,c->minute,2);*s++='-';s=digits(s,c->second,2);
 *s++='_';*s++=mark[0];*s++=mark[1];*s++='m';*s++=mark[3];*s++=mark[4];
 s=copy(copy(s,L"_fov"),angle);
 copy(s,L".txt");
 if(!CopyFileW(logPath,takePath,1)){
   if(GetLastError()!=80)return;
   *s++='_';s=digits(s,c->ms,3);copy(s,L".txt");
   if(!CopyFileW(logPath,takePath,1))return;
 }
 archived=1;
}
static void finishGame(void){
 // Request the normal Unreal shutdown path for our own child only.
 H window=0;
 while((window=FindWindowExW(0,window,L"UnrealWindow",0))){
   U pid=0;
   if(GetWindowThreadProcessId(window,&pid) && pid==pi.pid && IsWindowVisible(window) &&
      WaitForSingleObject(pi.process,0)==WAITING){
      PostMessageW(window,0x0010,0,0);
      return;
   }
 }
}
static U runTake(const W *mark,const W *angle){
 if(finish!=HOLD){
   while(WaitForSingleObject(pi.process,750)==WAITING){
     if(readTake()!=2)continue;
     // Leave a clean tail for a fade in the recording.
     if(WaitForSingleObject(pi.process,4000)==WAITING)finishGame();
     break;
   }
 }
 U code=1;
 if(WaitForSingleObject(pi.process,0xffffffffu)==0){
   GetExitCodeProcess(pi.process,&code);
   if(readTake())saveTake(mark,angle);
 }
 CloseHandle(pi.process);
 return code;
}
