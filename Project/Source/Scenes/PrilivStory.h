// Scene 2 "Priliv" (the falling Moon). The whole scene is a table of values by story time, written by
// Scripts/scene2/s2_timeline.py into Content/Scene2/Data (20 rows a second): places of the Moon, its pieces, the station
// and the viewer, parameters of the materials (MPC_Priliv), lights, exposure, fades. APrilivStory owns the story clock,
// reads the table and puts everything in its place every frame; nothing is spawned while the scene runs.
// The actors are found by their tags (set by Scripts/scene2/s2_game.py). The view: a camera actor moved by the table;
// the mouse turns the head on top of it (OtlivLook), the rim of the helmet stays with the body and follows the head
// only when it turns further than 40 degrees.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GameFramework/GameModeBase.h"
#include "PrilivStory.generated.h"

class UMaterialParameterCollection;
class ULightComponent;
class USkyLightComponent;
class APostProcessVolume;
class STextBlock;
class USoundBase;
class UAudioComponent;
class SWidget;

UCLASS()
class APrilivStory : public AActor
{
	GENERATED_BODY()
public:
	APrilivStory();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;

	static APrilivStory* Get(const UObject* WorldContext);

	double Seconds() const { return S; }
	// 0..1: at the moments the viewer must see, the look turned away by the mouse comes back to the story's own
	float StoryFocus() const { return Focus; }
	double StoryClock() const { return S; }
	// how far the mouse may turn the look (degrees around the story camera): while the hands hold the rail only the head
	// turns inside the helmet, +-70 to the sides, 50 down, 35 up from the body (SCENE2.md, the user's fix of 2026-12-01)
	void LookLimits(float& YMin, float& YMax, float& PMin, float& PMax) const;
	// from the camera modifier: where the head looks relative to the body, degrees
	void SetLook(float Yaw, float Pitch) { LookYaw = Yaw; LookPitch = Pitch; }

private:
	struct FChan
	{
		TCHAR Kind = 0;                 // T transform, K scale, H visible, P scalar, V vector, L light, X special
		FName Name;
		int32 Col = 0, Num = 0;
		TWeakObjectPtr<AActor> Actor;
		TWeakObjectPtr<ULightComponent> Light;
		int8 LastVis = -1;
	};
	struct FChapter { float Time; FString Name; bool bDone; };

	TArray<FChan> Chans;
	TArray<FChapter> Chapters;
	TArray<float> Data, Row;
	int32 Rows = 0, Cols = 0;
	float Dt = 0.05f, T0 = 0.f;
	bool bTable = false;
	void LoadTable();
	void Bind();
	void Apply();

	double S = -4.0, LastReal = 0.0;
	float Focus = 0.f, LookYaw = 0.f, LookPitch = 0.f, BodyOff = 0.f;
	float Anchor = 0.f, AnchorP = 0.f;      // the body against the story camera: yaw, pitch (X|body, X|bodyp)
	bool bHold = false;
	float Fade = 1.f, White = 0.f, Title = 0.f;
	int32 Recap = -1;
	bool bView = false;

	UPROPERTY() TObjectPtr<UMaterialParameterCollection> MPC;
	TWeakObjectPtr<AActor> Cam, Suit, Celestial;
	// the tether (SCENE2.md: taut in the pass of the Moon, it breaks at 6:35): eight pieces of a tube laid every frame along a
	// sagging line from TetherGrip (the reel or the left fist) to TetherHook (the carabiner on the ring); its length from
	// X|tether (cm). The Cable Component cost two thirds of the frame rate on this laptop: this is next to free.
	TWeakObjectPtr<AActor> TetherStart, TetherEnd;
	TArray<TWeakObjectPtr<class UStaticMeshComponent>> TetherSegs, TetherSegsA;     // B: grip - hook; A: reel - left fist
	TWeakObjectPtr<AActor> TetherReel;
	void LayTube(const TArray<TWeakObjectPtr<class UStaticMeshComponent>>& Segs, const FVector& A, const FVector& B, float Sag, bool bShow);
	FBox TubeBox = FBox(FVector(-1.f), FVector(1.f));
	float TetherLen = 0.f, TetherLenLast = 85.f;
	bool bTetherCut = false, bNoTether = false;
	double TetherCutAt = 0.0;
	FVector CutEndRel = FVector::ZeroVector;
	double TetherNextLog = 0.0;
	void TickTether();
	TWeakObjectPtr<APostProcessVolume> PPV;
	TWeakObjectPtr<USkyLightComponent> Sky;
	TSharedPtr<STextBlock> TitleText;
	TSharedPtr<STextBlock> HudText;      // the helmet's readouts at the lower edge of the view: pressure, oxygen, time
	TSharedPtr<SWidget> TitleRoot;

	// ---- sound (PrilivSound.cpp): layers by the story clock, table Content/Scene2/Data/priliv_audio.txt
	struct FSndLoop { FString Name; float Seconds = 0.f; TArray<float> Gain; };
	struct FSndShot { float S; FString Name; float Gain; float Seconds; };
	TArray<FSndLoop> SndLoops;
	TArray<FSndShot> SndEvents, SndLines;
	TArray<float> BreathRate, BreathGain, HeartBpm, HeartGain;
	float SndFrom = 0.f, SndStep = 1.f, SndDuck = 0.35f, SndCut = 537.f, BreathMid = 19.f, BreathHeavy = 29.f;
	float DuckNow = 1.f, VoiceLeft = -10.f;
	double BreathNext = 0.0, HeartNext = 0.0;
	int32 NextEvent = 0, NextLine = 0, SndMissing = 0;
	bool bSound = false, bSndCut = false;
	UPROPERTY() TMap<FName, TObjectPtr<USoundBase>> Snd;
	UPROPERTY() TArray<TObjectPtr<UAudioComponent>> LoopAC;
	TArray<TWeakObjectPtr<UAudioComponent>> LiveShots;
	void InitSound();
	void TickSound(float RealDt);
	void Shot(const FString& Name, float Gain);
	USoundBase* Sound(const FString& Name);
	float SndGrid(const TArray<float>& A, double Sec) const;

	// tests (command line): -StoryStart=150  -Shots=10,40,170
	TArray<float> Shots;

	// diagnostics log next to the game: chapters, clock, frame hitches. Nothing personal, nothing is sent anywhere.
	FString LogFile;
	double LogT0 = 0.0, LogNext = 0.0;
	float WorstMs = 0.f;
	int32 Frames = 0, Hitches = 0;
	void Log(const FString& Line);
	void TickLog(float RealDt);
};

UCLASS()
class APrilivGameMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	APrilivGameMode();
	virtual void StartPlay() override;
};
