// Walking in scene 1 (user's edit 2026-11-28: "let us walk ourselves, the story goes as we move").
// The whole scene stays one baked Level Sequence. AOtlivStory owns the "story clock" S (seconds of the story) and feeds
// it to the sequence through a time controller:
//   - story parts (orbit, landing, cockpit, the wave, the end): S runs with real time;
//   - walking out and running back: S runs while the player keeps up with the recorded path of the pilot's head
//     (OtlivRouteData.h); if he falls behind, the clock slows down and stops (the drone waits), if he is ahead, it runs
//     up to twice as fast. The wave is part of the clock, so it always hits when the player is in the cockpit;
//   - at the wreck the clock runs by time, the player walks around freely.
// The view target stays the film camera of the sequence (lens, zoom, exposure); while walking, the camera modifier
// (OtlivLook) replaces its position and rotation with the player's.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameFramework/Actor.h"
#include "OtlivWalk.generated.h"

class UBoxComponent;
class UAudioComponent;
class USoundBase;
class USoundAttenuation;
class UMaterialParameterCollection;
class ULevelSequencePlayer;

UENUM()
enum class EOtlivPhase : uint8 { Story0, Out, Wreck, Return, Story1 };

UCLASS()
class AOtlivPawn : public ACharacter
{
	GENERATED_BODY()
public:
	AOtlivPawn();
	static constexpr float HalfHeight = 86.f, Radius = 28.f, EyeUp = 82.f;      // cm; eyes 1.68 m above the floor
	FVector Eye() const { return GetActorLocation() + FVector(0.f, 0.f, EyeUp); }
	float Feet() const { return GetActorLocation().Z - HalfHeight; }
};

UCLASS()
class AOtlivStory : public AActor
{
	GENERATED_BODY()
public:
	AOtlivStory();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;

	static AOtlivStory* Get(const UObject* WorldContext);

	double Seconds() const { return S; }
	bool IsWalking() const { return Phase == EOtlivPhase::Out || Phase == EOtlivPhase::Wreck || Phase == EOtlivPhase::Return; }
	EOtlivPhase GetPhase() const { return Phase; }
	// the player's view while walking
	FVector WalkEye() const;
	FRotator WalkRot() const { return FRotator(WalkPitch, WalkYaw, 0.f); }
	// the lens: the story's focal length now, and the one the walking player sees (the base lens; zoom only at the key moments)
	float StoryFocal() const { return Col(S, 6); }
	float WalkFocal() const;
	// 0..1 after the story took the camera back: 0 = still the player's last view, 1 = the film camera
	float BackBlend() const { return BackAlpha; }
	// 0..1 in the story parts: at the moments the viewer must see (the wall of water, the blow, the second wave and the
	// title) the look turned away by the mouse is brought back to the story's own within a second
	float StoryFocus() const { return Focus; }
	FVector BackLoc = FVector::ZeroVector;
	FRotator BackRot = FRotator::ZeroRotator;
	// written by the camera modifier every frame: the last view the player saw
	FRotator LastViewRot = FRotator::ZeroRotator;

	// tests from Python in the editor: the same as -OtlivBot= and -StoryStart= on the command line
	UFUNCTION(BlueprintCallable, Category = "Otliv") void DebugSetup(const FString& BotName, float StartSeconds);
	UFUNCTION(BlueprintCallable, Category = "Otliv") FString DebugState() const;

private:
	// ---- clock
	double S = -3.0, LastReal = 0.0;
	float Rate = 1.f;
	EOtlivPhase Phase = EOtlivPhase::Story0;
	TWeakObjectPtr<ULevelSequencePlayer> Player;
	bool bClockSet = false;
	void FindSequence();
	void SetPhase(EOtlivPhase P);

	// ---- route
	TArray<float> Arc;                    // cm walked by the recorded head up to each row
	static int32 Row(double Sec);
	FVector Ghost(double Sec) const;
	float ArcAt(double Sec) const;
	float Col(double Sec, int32 C) const;                              // a column of the path table, interpolated
	int32 Nearest(const FVector& P, int32 I0, int32 I1) const;
	float ZoneDist(const FVector& P, FVector2D& OutNormal) const;      // > 0 = outside the walking zone, cm
	FVector2D Ahead(const FVector& P, float Cm) const;                 // direction to the point of the path Cm ahead of the player

	// ---- walking
	TWeakObjectPtr<AOtlivPawn> Pawn;
	float WalkYawT = 0.f, WalkPitchT = 0.f, WalkYaw = 0.f, WalkPitch = 0.f, Attn = 0.f;
	float EyeZ = 0.f, LookSens = 0.08f;
	float BodyYaw = 0.f, BodyPitch = 0.f, HeadYaw = 0.f, HeadPitch = 0.f;      // the body is the player's, the head may be the story's
	float BackAlpha = 1.f, Focus = 0.f;
	float Lead = 0.f;                     // cm: the player ahead (+) or behind (-) the recorded head, along the path
	float LagTime = 0.f, SinceLine = 100.f, OutTime = 0.f, StandTime = 0.f;
	bool bAuto = false;                   // the story walks the player to the ship
	void BeginWalk();
	void EndWalk();
	void TickWalk(float Dt);
	bool InAirlock() const;
	void Hurry(bool bBack, const TCHAR* Why);

	// ---- collision made of boxes (ship interior, ramp, ground); meshes: see BeginPlay
	UPROPERTY() TArray<TObjectPtr<UBoxComponent>> Boxes;
	void AddBox(const FVector& Center, const FVector& Extent, const FRotator& Rot = FRotator::ZeroRotator);
	void SetupCollision();

	// ---- rings on the water under the player's steps
	UPROPERTY() TObjectPtr<UMaterialParameterCollection> MPC;
	TArray<FLinearColor> Steps;
	float StepDist = 0.f; int32 StepNo = 0;
	void TickRings();

	// ---- sound by the story clock (OtlivSound.cpp): the fixed mix before and after the walk, layers during it
	UPROPERTY() TMap<FName, TObjectPtr<USoundBase>> Snd;
	UPROPERTY() TArray<TObjectPtr<UAudioComponent>> LoopAC;
	UPROPERTY() TObjectPtr<UAudioComponent> MixAC;
	UPROPERTY() TObjectPtr<UAudioComponent> DroneAC;
	UPROPERTY() TObjectPtr<UAudioComponent> NicheAC;
	UPROPERTY() TObjectPtr<USoundBase> MixSound;
	UPROPERTY() TObjectPtr<USoundAttenuation> PanOnly;
	float WalkFade = 0.f, DuckNow = 1.f, VoiceLeft = -10.f, MixVol = 0.f, BellIn = 3.f, Bell2In = 0.f, BreathIn = 1.f, AlarmIn = 0.f;
	float NicheGain = 0.f, NicheRef = 330.f;
	FVector NichePos = FVector::ZeroVector;
	double PrevS = -1000.0, Beat = 0.0;
	int32 NextLine = 0, BeatNo = -1;
	void InitSound();
	void TickSound(float Dt);
	void SoundBeginWalk();
	void SayHurry(bool bBack);
	void StepSound(bool bRun, bool bMetal);
	void Shot2D(const TCHAR* Name, float Gain);
	void ShotAt(const TCHAR* Name, const FVector& Where, float Gain);
	bool Say(const TCHAR* Name, float Gain, float Seconds);
	USoundBase* Sound(const TCHAR* Name) const;

	// ---- test bot and frames (command line): -OtlivBot=follow|stand|lazy|side  -OtlivShots=115,130  -StoryStart=108
	enum class EBot : uint8 { None, Follow, Stand, Lazy, Side } Bot = EBot::None;
	TArray<float> Shots;
	float SideTime = 0.f;

	// ---- diagnostics log next to the game: phase, clock, frame hitches. Nothing personal, nothing is sent anywhere.
	FString LogFile, LogBuf;
	double LogT0 = 0.0, LogNext = 0.0;
	float WorstMs = 0.f; int32 Frames = 0, Hitches = 0;
	void Log(const FString& Line, bool bFlush = false);
	void TickLog(float RealDt);
};
