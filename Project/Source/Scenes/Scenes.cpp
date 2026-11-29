#include "Modules/ModuleManager.h"
#include "GameMapsSettings.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

// One program for all the scenes. Scene 1 starts as before (double click). Scene 2:  Scenes.exe -Scene=2  (Priliv.bat):
// the map the game opens first is replaced before the engine loads it, so scene 1 is not loaded at all.
class FScenesModule : public FDefaultGameModuleImpl
{
public:
	virtual void StartupModule() override
	{
		int32 Scene = 1;
		if (!GIsEditor && FParse::Value(FCommandLine::Get(), TEXT("Scene="), Scene) && Scene == 2)
		{
			UGameMapsSettings::SetGameDefaultMap(TEXT("/Game/Scene2/L_Priliv"));
		}
	}
};

IMPLEMENT_PRIMARY_GAME_MODULE(FScenesModule, Scenes, "Scenes");
