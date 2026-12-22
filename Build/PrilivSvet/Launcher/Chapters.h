// The exported game accepts a horizontal field of view and a start time.
// Preview frames are captured inside the same scene at 106 degrees.
// Each perspective is a centre crop using tan(fov / 2) / tan(53).
typedef struct { const W *time,*mark,*title,*note; } Cue;
static const Cue chapters[]={
 {L"0",L"00:00",L"Янтарь-4",L"Выход в открытый космос. Поднимается светофильтр."},
 {L"48",L"00:48",L"Ретранслятор",L"На корпусе станции последовательно загораются сигналы."},
 {L"101",L"01:41",L"Предупреждение",L"В шлеме звучит предупреждение о сближении."},
 {L"138",L"02:18",L"Поворот к Луне",L"Опустите взгляд, чтобы увидеть руки на поручне."},
 {L"162",L"02:42",L"Затмение",L"Солнечный диск скрывается за лунным рельефом."},
 {L"193",L"03:13",L"Выход из тени",L"Вдоль лунного края проступает солнечная корона."},
 {L"249",L"04:09",L"Сближение",L"Луна приближается к Земле. Над океаном закручивается вихрь."},
 {L"316",L"05:16",L"Первые разломы",L"Из трещин на лунном крае поднимается пыль."},
 {L"377",L"06:17",L"Разрушение коры",L"Над трещинами поднимаются струи пыли и обломки коры."},
 {L"399",L"06:39",L"Поле обломков",L"Между Луной и станцией проносятся камни."},
 {L"411",L"06:51",L"Вход в атмосферу",L"На облаках появляются первые огненные следы."},
 {L"455",L"07:35",L"Удар по станции",L"Обломки задевают обшивку и солнечную батарею."},
 {L"490",L"08:10",L"Обрыв фала",L"Поручень уходит из рук. Станция остаётся позади."},
 {L"508",L"08:28",L"Главный удар",L"Глыба раскалывается при ударе. В кадре проходит шаттл."},
 {L"532",L"08:52",L"Фронт волны",L"Горячая порода взлетает над облаками. Гаснет индикатор."},
 {L"549",L"09:09",L"Второй удар",L"Обломки взлетают над ночной стороной Земли."},
 {L"595",L"09:55",L"Третий удар",L"Третья глыба разлетается над освещёнными облаками."},
 {L"644",L"10:44",L"Последний осколок",L"Среди обломков виден камень, летящий прямо на нас."}
};
enum { N=sizeof(chapters)/sizeof(*chapters), WIDTH=1064, HEIGHT=650, FIRST=65, STEP=30 };
static const W *lensName[]={L"74°  Ближе",L"93°  Общий",L"106°  Шире"};
static const W *lensValue[]={L"74",L"93",L"106"};
static const W *ending[]={L"К главам",L"Выход",L"Чёрный экран"};
static const int crop[]={568,794,1000};
static int selection=0,lens=1,go=0,hot=-1,scale=1000;
typedef struct { int x,y; } Point;
typedef struct { int l,t,r,b; } Rect;
typedef struct { H window; U id; Q wp; I lp; U time; Point pt; U priv; } Msg;
typedef struct { H dc; int erase; Rect rect; int restore,update; unsigned char spare[32]; } Paint;
typedef I (*Proc)(H,U,Q,I);
typedef struct { U style; Proc proc; int cls,win; H module,icon,cursor,brush; const W *menu,*name; } Class;
extern H GetModuleHandleW(const W*);
extern H FindResourceW(H,const W*,const W*);
extern H LoadResource(H,H);
extern H LockResource(H);
extern U SizeofResource(H,H);
extern H LoadCursorW(H,const W*);
extern H LoadIconW(H,const W*);
extern int SetProcessDPIAware(void);
extern int SystemParametersInfoW(U,U,H,U);
extern int AdjustWindowRect(Rect*,U,int);
extern H GetDC(H);
extern int ReleaseDC(H,H);
extern int GetDeviceCaps(H,int);
extern W RegisterClassW(Class*);
extern H CreateWindowExW(U,const W*,const W*,U,int,int,int,int,H,H,H,H);
extern int DestroyWindow(H);
extern int ShowWindow(H,int);
extern int UpdateWindow(H);
extern int SetForegroundWindow(H);
extern int GetMessageW(Msg*,H,U,U);
extern int TranslateMessage(Msg*);
extern I DispatchMessageW(Msg*);
extern I DefWindowProcW(H,U,Q,I);
extern void PostQuitMessage(int);
extern H BeginPaint(H,Paint*);
extern int EndPaint(H,Paint*);
extern int InvalidateRect(H,const Rect*,int);
extern int FillRect(H,const Rect*,H);
extern int DrawTextW(H,const W*,int,Rect*,U);
extern int DrawIconEx(H,int,int,H,int,int,U,H,U);
extern H GetStockObject(int);
extern H SelectObject(H,H);
extern U SetTextColor(H,U);
extern int SetBkMode(H,int);
extern U SetDCBrushColor(H,U);
extern H CreateFontW(int,int,int,int,int,U,U,U,U,U,U,U,U,const W*);
extern H CreateCompatibleBitmap(H,int,int);
extern H CreateCompatibleDC(H);
extern int DeleteDC(H);
extern int DeleteObject(H);
extern int BitBlt(H,int,int,int,int,H,int,int,U);
typedef struct { U version; H callback; int thread,codecs; } GdiInput;
extern int GdiplusStartup(Q*,const GdiInput*,H);
extern void GdiplusShutdown(Q);
extern int GdipLoadImageFromStream(H,H*);
extern int GdipDisposeImage(H);
extern int GdipCreateFromHDC(H,H*);
extern int GdipDeleteGraphics(H);
extern int GdipSetInterpolationMode(H,int);
extern int GdipGetImageWidth(H,U*);
extern int GdipGetImageHeight(H,U*);
extern int GdipDrawImageRectRectI(H,H,int,int,int,int,int,int,int,int,int,H,H,H);
extern H SHCreateMemStream(const unsigned char*,U);
typedef struct {H query,add; U (*release)(H);} StreamV;
static H app,icon,fonts[7],image[N],stream[N];
static Q token;
static int sc(int v){return (v*scale+500)/1000;}
static U rgb(U a){return ((a&255)<<16)|(a&0xff00)|(a>>16);}
static Rect box(int x,int y,int w,int h){Rect r={sc(x),sc(y),sc(x+w),sc(y+h)};return r;}
static void fill(H dc,int x,int y,int w,int h,U color){
 Rect b=box(x,y,w,h);SetDCBrushColor(dc,rgb(color));FillRect(dc,&b,GetStockObject(18));
}
static void type(H dc,int f,U color,int x,int y,int w,int h,const W *s,int align){
 Rect b=box(x,y,w,h);SelectObject(dc,fonts[f]);SetTextColor(dc,rgb(color));
 DrawTextW(dc,s,-1,&b,0x20|4|0x800|0x8000|align);
}
static void picture(H dc,int i){
 fill(dc,32,76,624,351,0x030608);
 if(!token)return;
 if(!stream[i]){
   H res=FindResourceW(app,(const W*)(Q)(100+i),(const W*)10);
   if(!res)return;
   stream[i]=SHCreateMemStream(LockResource(LoadResource(app,res)),SizeofResource(app,res));
   if(stream[i])GdipLoadImageFromStream(stream[i],&image[i]);
 }
 if(!image[i])return;
 H gd=0;U w=0,h=0;
 if(GdipGetImageWidth(image[i],&w)||GdipGetImageHeight(image[i],&h)||GdipCreateFromHDC(dc,&gd))return;
 GdipSetInterpolationMode(gd,7);
 int dw=w*crop[lens]/1000,dh=h*crop[lens]/1000;
 GdipDrawImageRectRectI(gd,image[i],sc(32),sc(76),sc(624),sc(351),((int)w-dw)/2,((int)h-dh)/2,dw,dh,2,0,0,0);
 GdipDeleteGraphics(gd);
}
enum { paper=0xF2F5F7,muted=0xA1B1C1,shadow=0x667D91,accent=0xF5C282,panel=0x101B25,sel=0x31302C };
static void panelDraw(H dc){
 SetBkMode(dc,1);
 fill(dc,0,0,WIDTH,HEIGHT,0x0A121A);
 fill(dc,688,0,376,HEIGHT,panel);
 DrawIconEx(dc,sc(32),sc(19),icon,sc(36),sc(36),0,0,3);
 type(dc,3,paper,80,16,266,40,L"Падение Луны",0);
 type(dc,0,archived?accent:muted,345,18,311,38,
      archived?L"Журнал дубля сохранён в Takes":L"Мышь — обзор     /     11 мин 30 с",2);
 type(dc,2,paper,713,15,140,36,L"Главы",0);
 type(dc,0,muted,832,16,200,36,L"Стрелки  ↑  ↓",2);
 fill(dc,710,55,330,1,0x293846);
 for(int i=0;i<N;i++){
    int y=FIRST+i*STEP,active=selection==i;
    if(active || hot==i)fill(dc,702,y,346,30,active?sel:0x1C2B38);
    if(active)fill(dc,702,y,3,30,accent);
    type(dc,4,active?accent:muted,718,y,60,30,chapters[i].mark,0);
    type(dc,active?5:1,active?paper:0xD5DEE6,789,y,256,30,chapters[i].title,0);
 }
 fill(dc,710,614,330,1,0x293846);
 type(dc,0,muted,710,616,330,29,L"Двойной щелчок запустит главу",1);
 picture(dc,selection);
 type(dc,6,accent,32,442,83,40,chapters[selection].mark,0);
 type(dc,3,paper,118,442,539,40,chapters[selection].title,0);
 type(dc,1,muted,32,482,624,27,chapters[selection].note,0);
 type(dc,0,muted,32,521,280,26,L"УГОЛ ОБЗОРА     ←  →",0);
 for(int i=0;i<3;i++){
    int active=lens==i,x=32+130*i;
    fill(dc,x,552,124,44,active?0x243747:(hot==N+i?0x1D2E3D:0x14212D));
    if(active)fill(dc,x,594,124,2,accent);
    type(dc,active?5:1,active?paper:muted,x,552,124,44,lensName[i],1);
 }
 fill(dc,438,552,218,44,hot==N+3?0xffdaa9:accent);
 type(dc,5,0x101820,438,552,218,44,selection?L"Начать с главы":L"Запустить сцену",1);
 type(dc,0,muted,32,607,205,32,L"ПОСЛЕ ФИНАЛА     Tab",0);
 for(int i=0;i<3;i++){
    int x=248+i*138,active=finish==i;
    fill(dc,x,607,132,32,active?0x243747:(hot==N+4+i?0x1D2E3D:0x101B25));
    if(active)fill(dc,x,637,132,2,accent);
    type(dc,0,active?paper:muted,x,607,132,32,ending[i],1);
 }
}
static int hit(int x,int y){
 if(x>=702 && x<1048 && y>=FIRST && y<FIRST+STEP*N)return (y-FIRST)/STEP;
 if(y>=607 && y<639)for(int i=0;i<3;i++)if(x>=248+i*138 && x<380+i*138)return N+4+i;
 if(y>=552 && y<596){
  if(x>=438 && x<656)return N+3;
  for(int i=0;i<3;i++)if(x>=32+i*130 && x<156+i*130)return N+i;
 }
 return -1;
}
static I events(H window,U msg,Q w,I l){
 switch(msg){
  case 2:PostQuitMessage(0);return 0;
  case 0x14:return 1;
  case 15:{
   Paint ps;H dest=BeginPaint(window,&ps),dc=CreateCompatibleDC(dest);
   H bmp=CreateCompatibleBitmap(dest,sc(WIDTH),sc(HEIGHT));
   H old=SelectObject(dc,bmp);
   panelDraw(dc);
   BitBlt(dest,0,0,sc(WIDTH),sc(HEIGHT),dc,0,0,0xCC0020);
   SelectObject(dc,old);DeleteObject(bmp);DeleteDC(dc);EndPaint(window,&ps);return 0;
  }
  case 0x100:
   switch(w){
    case 27:DestroyWindow(window);return 0;
    case 9:finish=(finish+((GetAsyncKeyState(16)&0x8000)?2:1))%3;break;
    case 13:case 32:go=1;DestroyWindow(window);return 0;
    case 36:selection=0;break;
    case 35:selection=N-1;break;
    case 38:selection=(selection+N-1)%N;break;
    case 40:selection=(selection+1)%N;break;
    case 37:lens=(lens+2)%3;break;
    case 39:lens=(lens+1)%3;break;
    default:return DefWindowProcW(window,msg,w,l);
   }
   hot=-1;break;
  case 0x20A:{
    if((short)(w>>16)>0){if(selection>0)--selection;}
    else if(selection<N-1)++selection;
    hot=-1;break;
  }
  case 0x200:case 0x201:case 0x203:{
    int k=hit(((short)l)*1000/scale,((short)(l>>16))*1000/scale);
    if(msg==0x200 && k==hot)return 0;
    hot=k;
    if(msg!=0x200 && k>=0){
     if(k<N)selection=k;
     if(k==N+3 || (msg==0x203 && k<N)){go=1;DestroyWindow(window);return 0;}
     if(k>=N && k<N+3)lens=k-N;
     if(k>=N+4 && k<N+7)finish=k-(N+4);
    }
    break;
  }
  default:return DefWindowProcW(window,msg,w,l);
 }
 InvalidateRect(window,0,0);return 0;
}
static int chapter(void){
 go=0;hot=-1;token=0;
 if(!app){
    SetProcessDPIAware();
    app=GetModuleHandleW(0);icon=LoadIconW(app,(const W*)1);
    Class wc={8,events,0,0,app,icon,LoadCursorW(0,(const W*)32512),0,0,L"PrilivChapters"};
    if(!RegisterClassW(&wc))return 0;
 }
 Rect work={0,0,1280,720};
 SystemParametersInfoW(48,0,&work,0);
 H screen=GetDC(0);scale=1000*GetDeviceCaps(screen,90)/96;ReleaseDC(0,screen);
 int maxW=(work.r-work.l-24)*1000/WIDTH,maxH=(work.b-work.t-60)*1000/HEIGHT;
 if(scale>maxW)scale=maxW;
 if(scale>maxH)scale=maxH;
 if(scale<500)scale=500;
 Rect r=box(0,0,WIDTH,HEIGHT);
 const U style=0x00CA0000;
 AdjustWindowRect(&r,style,0);
 int w=r.r-r.l,h=r.b-r.t;
 H window=CreateWindowExW(0,L"PrilivChapters",L"Падение Луны   /   Горизонт 1.4   /   Выбор главы",style,(work.r+work.l-w)/2,(work.b+work.t-h)/2,w,h,0,0,app,0);
 if(!window)return 0;
 GdiInput input={1,0,0,0};
 if(GdiplusStartup(&token,&input,0))token=0;
 const int sizes[]={14,17,20,27,16,17,21},weights[]={400,400,600,700,400,600,600};
 for(int i=0;i<7;i++){
  fonts[i]=CreateFontW(-sc(sizes[i]),0,0,0,weights[i],0,0,0,1,0,0,5,0,(i==4||i==6)?L"Consolas":L"Segoe UI");
 }
 ShowWindow(window,5);UpdateWindow(window);SetForegroundWindow(window);
 Msg msg;
 while(GetMessageW(&msg,0,0,0)>0){TranslateMessage(&msg);DispatchMessageW(&msg);}
 for(int i=0;i<N;i++){
  if(image[i])GdipDisposeImage(image[i]);
  if(stream[i])(*(StreamV**)stream[i])->release(stream[i]);
  image[i]=stream[i]=0;
 }
 if(token)GdiplusShutdown(token);
 for(int i=0;i<7;i++)DeleteObject(fonts[i]);
 return go;
}
