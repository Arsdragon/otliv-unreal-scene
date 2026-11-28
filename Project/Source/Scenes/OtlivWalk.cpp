#include "OtlivWalk.h"
#include "OtlivRouteData.h"
#include "LevelSequenceActor.h"
#include "LevelSequencePlayer.h"
#include "MovieSceneTimeController.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "EngineUtils.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "UnrealClient.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RHIGlobals.h"
#include "UnrealEngine.h"


namespace
{
	const TCHAR* GBuildName = TEXT("Otliv v1.3-proto3");
	const double SEnd = 551.0;
	// meshes the player collides with (by the name of the static mesh; triangle collision is switched on in the assets
	// by Project/Scripts/scene1/s9_walk.py). Everything else in the level gets no collision at all.
	const TCHAR* GSolid[] = { TEXT("ext_hull"), TEXT("ext_gear"), TEXT("wr_") };
	const TCHAR* GNotSolid[] = { TEXT("wr_panel"), TEXT("wr_storage") };          // they move in the story
	// story seconds where the free look gives way to the story camera (user's edit 2026-11-28, item 5): the wall of
	// water seen from the cockpit, the crest and the blow, the second wave and the title. (The "ridge" and the
	// measurement fall into the walk: there the head is turned softly, see OtlivRouteData.h, Attn.)
	const float GFocus[][2] = { { 429.f, 434.f }, { 452.f, 464.f }, { 527.f, 551.f } };

	// the sequence asks "what time is it" - the answer is the story clock
	struct FOtlivClock : public FMovieSceneTimeController
	{
		TWeakObjectPtr<const AOtlivStory> Story;
		virtual FFrameTime OnRequestCurrentTime(const FQualifiedFrameTime& InCurrentTime, float InPlayRate) override
		{
			const double Sec = Story.IsValid() ? Story->Seconds() : InCurrentTime.AsSeconds();
			return InCurrentTime.Rate.AsFrameTime(Sec);
		}
	};

	// how fast the clock runs for a given lead of the player over the recorded head (cm along the path).
	// On the way out the clock catches up hard (up to x4 within 3 m): the recorded pilot dawdles at the ship (he comes
	// down the ramp slowly, stands 8 s looking back), and the drone is tied to him - a brisk player would leave the
	// drone behind. So the story hurries after the player and the drone stays in front from the first step
	// (director, 2026-11-28). On the way back the old gentle curve is enough: the drone flies 7 m ahead there.
	float Gate(float L, float Floor, bool bOut)
	{
		float R;
		if (L < -800.f) R = 0.f;
		else if (L < -300.f) R = (L + 800.f) / 500.f;
		else if (bOut) R = L <= 0.f ? 1.f : 1.f + 3.f * FMath::Min(L / 300.f, 1.f);
		else if (L <= 100.f) R = 1.f;
		else if (L <= 500.f) R = 1.f + 0.5f * (L - 100.f) / 400.f;
		else R = 1.5f + 0.5f * FMath::Min((L - 500.f) / 1000.f, 1.f);
		return FMath::Max(R, Floor);
	}

	const TCHAR* PhaseName(EOtlivPhase P)
	{
		switch (P)
		{
		case EOtlivPhase::Story0: return TEXT("story");
		case EOtlivPhase::Out: return TEXT("walk-out");
		case EOtlivPhase::Wreck: return TEXT("wreck");
		case EOtlivPhase::Return: return TEXT("run-back");
		default: return TEXT("story-end");
		}
	}
}

// ------------------------------------------------------------------------------------------------ the pawn

AOtlivPawn::AOtlivPawn()
{
	GetCapsuleComponent()->InitCapsuleSize(Radius, HalfHeight);
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);       // until the walk begins
	bUseControllerRotationYaw = false;
	UCharacterMovementComponent* M = GetCharacterMovement();
	M->MaxWalkSpeed = 260.f;
	M->MaxAcceleration = 900.f;
	M->BrakingDecelerationWalking = 1100.f;
	M->GroundFriction = 8.f;
	M->MaxStepHeight = 45.f;
	M->SetWalkableFloorAngle(40.f);
	M->bOrientRotationToMovement = false;
	M->AirControl = 0.2f;
}

// ------------------------------------------------------------------------------------------------ the story

AOtlivStory::AOtlivStory()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

AOtlivStory* AOtlivStory::Get(const UObject* WorldContext)
{
	if (const UWorld* W = WorldContext ? WorldContext->GetWorld() : nullptr)
	{
		for (TActorIterator<AOtlivStory> It(W); It; ++It) { return *It; }
	}
	return nullptr;
}

void AOtlivStory::BeginPlay()
{
	Super::BeginPlay();
	// the path
	Arc.SetNum(OtlivRoute::Num);
	Arc[0] = 0.f;
	for (int32 i = 1; i < OtlivRoute::Num; ++i)
	{
		Arc[i] = Arc[i - 1] + FVector2D::Distance(FVector2D(OtlivRoute::Rows[i][1], OtlivRoute::Rows[i][2]), FVector2D(OtlivRoute::Rows[i - 1][1], OtlivRoute::Rows[i - 1][2]));
	}
	// command line (tests)
	const TCHAR* Cmd = FCommandLine::Get();
	FString BotS, ShotS;
	float Start = 0.f;
	FParse::Value(Cmd, TEXT("OtlivBot="), BotS);
	FParse::Value(Cmd, TEXT("OtlivShots="), ShotS, false);
	FParse::Value(Cmd, TEXT("LookSens="), LookSens);
	if (FParse::Value(Cmd, TEXT("StoryStart="), Start) && Start > 0.f) { S = Start; }
	TArray<FString> Parts;
	ShotS.ParseIntoArray(Parts, TEXT(","));
	for (const FString& P : Parts) { Shots.Add(FCString::Atof(*P)); }
	// the log: next to the game in a build, in Saved while in the editor
	LogFile = FPaths::Combine(GIsEditor ? FPaths::ProjectSavedDir() : FPaths::RootDir(), TEXT("otliv_log.txt"));
	LogT0 = LastReal = FPlatformTime::Seconds();
	LogNext = LogT0 + 10.0;
	const FString Head = FString::Printf(TEXT("%s\r\nvideo: %s, %d x %d\r\ncolumns: seconds since start, story clock, event\r\n"),
		GBuildName, *GRHIAdapterName, GSystemResolution.ResX, GSystemResolution.ResY);
	FFileHelper::SaveStringToFile(Head, *LogFile, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	DebugSetup(BotS, 0.f);

	MPC = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Scene1/MPC_Otliv.MPC_Otliv"));
	SetupCollision();
	InitSound();
	FindSequence();
}

void AOtlivStory::EndPlay(const EEndPlayReason::Type Reason)
{
	Log(TEXT("end"), true);
	Super::EndPlay(Reason);
}

void AOtlivStory::DebugSetup(const FString& BotName, float StartSeconds)
{
	Bot = BotName == TEXT("follow") ? EBot::Follow : BotName == TEXT("stand") ? EBot::Stand : BotName == TEXT("lazy") ? EBot::Lazy
		: BotName == TEXT("side") ? EBot::Side : EBot::None;
	if (StartSeconds > 0.f)
	{
		if (IsWalking()) { EndWalk(); }
		S = StartSeconds; Phase = EOtlivPhase::Story0; BackAlpha = 1.f; bAuto = false; LagTime = 0.f; SideTime = 0.f;
	}
	if (Bot != EBot::None || StartSeconds > 0.f) { Log(FString::Printf(TEXT("test: bot=%s start=%.1f"), *BotName, StartSeconds), true); }
}

FString AOtlivStory::DebugState() const
{
	const FVector P = Pawn.IsValid() ? Pawn->GetActorLocation() : FVector::ZeroVector;
	return FString::Printf(TEXT("S=%.2f phase=%s rate=%.2f lead=%.1fm auto=%d pos=(%.1f, %.1f, %.2f)m yaw=%.0f clock=%d"),
		S, PhaseName(Phase), Rate, Lead / 100.f, bAuto ? 1 : 0, P.X / 100.f, P.Y / 100.f, P.Z / 100.f, WalkYaw, bClockSet ? 1 : 0);
}

void AOtlivStory::FindSequence()
{
	for (TActorIterator<ALevelSequenceActor> It(GetWorld()); It; ++It)
	{
		if (ULevelSequencePlayer* P = It->GetSequencePlayer())
		{
			TSharedPtr<FOtlivClock> Clock = MakeShared<FOtlivClock>();
			Clock->Story = this;
			P->SetTimeControllerDirectly(Clock);
			Player = P; bClockSet = true;
			Log(TEXT("clock: the sequence follows the story clock"), true);
			return;
		}
	}
}

void AOtlivStory::SetPhase(EOtlivPhase P)
{
	if (P == Phase) { return; }
	Phase = P;
	Log(FString::Printf(TEXT("phase: %s"), PhaseName(P)), true);
}

// ---------------------------------------------------------------- the path

int32 AOtlivStory::Row(double Sec)
{
	return FMath::Clamp(FMath::RoundToInt32((Sec - OtlivRoute::T0) / OtlivRoute::Step), 0, OtlivRoute::Num - 1);
}

FVector AOtlivStory::Ghost(double Sec) const
{
	const double F = FMath::Clamp((Sec - OtlivRoute::T0) / OtlivRoute::Step, 0.0, double(OtlivRoute::Num - 1));
	const int32 I = FMath::Min(int32(F), OtlivRoute::Num - 2);
	const float K = float(F - I);
	return FMath::Lerp(FVector(OtlivRoute::Rows[I][1], OtlivRoute::Rows[I][2], OtlivRoute::Rows[I][3]), FVector(OtlivRoute::Rows[I + 1][1], OtlivRoute::Rows[I + 1][2], OtlivRoute::Rows[I + 1][3]), K);
}

float AOtlivStory::Col(double Sec, int32 C) const
{
	const double F = FMath::Clamp((Sec - OtlivRoute::T0) / OtlivRoute::Step, 0.0, double(OtlivRoute::Num - 1));
	const int32 I = FMath::Min(int32(F), OtlivRoute::Num - 2);
	return FMath::Lerp(OtlivRoute::Rows[I][C], OtlivRoute::Rows[I + 1][C], float(F - I));
}

float AOtlivStory::WalkFocal() const
{
	return FMath::Lerp(Col(S, 7), Col(S, 6), FMath::SmoothStep(0.f, 1.f, Attn));
}

float AOtlivStory::ArcAt(double Sec) const
{
	const double F = FMath::Clamp((Sec - OtlivRoute::T0) / OtlivRoute::Step, 0.0, double(OtlivRoute::Num - 1));
	const int32 I = FMath::Min(int32(F), OtlivRoute::Num - 2);
	return FMath::Lerp(Arc[I], Arc[I + 1], float(F - I));
}

int32 AOtlivStory::Nearest(const FVector& P, int32 I0, int32 I1) const
{
	int32 Best = I0; float BestD = TNumericLimits<float>::Max();
	for (int32 i = I0; i <= I1; ++i)
	{
		const float D = FMath::Square(OtlivRoute::Rows[i][1] - P.X) + FMath::Square(OtlivRoute::Rows[i][2] - P.Y);
		if (D < BestD) { BestD = D; Best = i; }
	}
	return Best;
}

float AOtlivStory::ZoneDist(const FVector& P, FVector2D& OutNormal) const
{
	const FVector2D Q(P.X, P.Y);
	// the corridor around the whole walking path (out and back)
	const int32 I = Nearest(P, Row(OtlivRoute::SGive), Row(OtlivRoute::STake));
	const FVector2D R(OtlivRoute::Rows[I][1], OtlivRoute::Rows[I][2]);
	float D = FVector2D::Distance(Q, R) - OtlivRoute::RouteHalf;
	FVector2D From = R;
	const float DShip = Q.Size() - OtlivRoute::ShipR;
	if (DShip < D) { D = DShip; From = FVector2D::ZeroVector; }
	const FVector2D Wr(OtlivRoute::WreckX, OtlivRoute::WreckY);
	const float DWreck = FVector2D::Distance(Q, Wr) - OtlivRoute::WreckR;
	if (DWreck < D) { D = DWreck; From = Wr; }
	OutNormal = (Q - From).GetSafeNormal();
	return D;
}

FVector2D AOtlivStory::Ahead(const FVector& P, float Cm) const
{
	const bool bBack = Phase == EOtlivPhase::Return;
	const int32 Lo = Row(bBack ? OtlivRoute::SWreck1 : OtlivRoute::SGive), Hi = Row(bBack ? OtlivRoute::STake + 3.0 : OtlivRoute::SWreck0);
	int32 I = Nearest(P, FMath::Clamp(Row(S - 12.0), Lo, Hi), FMath::Clamp(Row(S + 15.0), Lo, Hi));
	const float A0 = Arc[I];
	while (I < Hi && Arc[I] < A0 + Cm) { ++I; }
	return (FVector2D(OtlivRoute::Rows[I][1], OtlivRoute::Rows[I][2]) - FVector2D(P.X, P.Y)).GetSafeNormal();
}

// ---------------------------------------------------------------- walking

FVector AOtlivStory::WalkEye() const
{
	if (!Pawn.IsValid()) { return BackLoc; }
	const FVector P = Pawn->GetActorLocation();
	return FVector(P.X, P.Y, EyeZ);
}

bool AOtlivStory::InAirlock() const
{
	if (!Pawn.IsValid()) { return false; }
	const FVector P = Pawn->GetActorLocation();
	return P.X > -200.f && P.X < 215.f && FMath::Abs(P.Y) < 95.f && Pawn->Feet() > 120.f;
}

void AOtlivStory::BeginWalk()
{
	AOtlivPawn* P = Pawn.Get();
	if (!P) { return; }
	const FVector G = Ghost(S);
	P->SetActorLocation(G - FVector(0.f, 0.f, AOtlivPawn::EyeUp), false, nullptr, ETeleportType::TeleportPhysics);
	P->GetCapsuleComponent()->SetCollisionProfileName(TEXT("Pawn"));
	P->GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	P->GetCharacterMovement()->StopMovementImmediately();
	P->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
	EyeZ = G.Z;
	WalkYaw = WalkYawT = BodyYaw = LastViewRot.Yaw;
	WalkPitch = WalkPitchT = BodyPitch = FMath::Clamp(FRotator::NormalizeAxis(LastViewRot.Pitch), -80.f, 80.f);
	HeadYaw = HeadPitch = 0.f;
	Attn = 0.f; Lead = 0.f; LagTime = 0.f; bAuto = false; Steps.Reset(); StepDist = 0.f;
	SoundBeginWalk();
	SetPhase(S < OtlivRoute::SWreck0 ? EOtlivPhase::Out : S < OtlivRoute::SWreck1 ? EOtlivPhase::Wreck : EOtlivPhase::Return);
}

void AOtlivStory::EndWalk()
{
	BackLoc = WalkEye(); BackRot = WalkRot(); BackAlpha = 0.f;
	if (AOtlivPawn* P = Pawn.Get())
	{
		P->GetCharacterMovement()->StopMovementImmediately();
		P->GetCharacterMovement()->DisableMovement();
		P->GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	bAuto = false;
	SetPhase(EOtlivPhase::Story1);
}

void AOtlivStory::Hurry(bool bBack, const TCHAR* Why)
{
	SinceLine = 0.f;
	Log(FString::Printf(TEXT("hurry: %s"), Why), true);
	SayHurry(bBack);
}

void AOtlivStory::TickWalk(float Dt)
{
	AOtlivPawn* P = Pawn.Get();
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!P || !PC) { Rate = 1.f; return; }
	UCharacterMovementComponent* M = P->GetCharacterMovement();
	const FVector Pos = P->GetActorLocation();

	if (Phase == EOtlivPhase::Out && S >= OtlivRoute::SWreck0) { SetPhase(EOtlivPhase::Wreck); }
	if (Phase == EOtlivPhase::Wreck && S >= OtlivRoute::SWreck1) { SetPhase(EOtlivPhase::Return); LagTime = 0.f; }

	bool bAttn = false;
	for (int32 i = 0; i < OtlivRoute::AttnNum; ++i) { if (S >= OtlivRoute::Attn[i][0] && S <= OtlivRoute::Attn[i][1]) { bAttn = true; } }

	// ---- the clock: lead of the player over the recorded head
	if (Phase == EOtlivPhase::Out || Phase == EOtlivPhase::Return)
	{
		const bool bBack = Phase == EOtlivPhase::Return;
		const int32 Lo = Row(bBack ? OtlivRoute::SWreck1 : OtlivRoute::SGive), Hi = Row(bBack ? OtlivRoute::STake + 3.0 : OtlivRoute::SWreck0);
		const int32 I = Nearest(Pos, FMath::Clamp(Row(S - 10.0), Lo, Hi), FMath::Clamp(Row(S + 15.0), Lo, Hi));
		Lead = Arc[I] - ArcAt(S);
		Rate = Gate(Lead, (bBack && !bAuto) ? 0.35f : 0.f, !bBack);
		if (bBack && InAirlock()) { Rate = FMath::Max(Rate, 2.f); }
		if (bAttn) { Rate = FMath::Min(Rate, 1.5f); }          // the moments the player must see are not rushed through
	}
	else
	{
		Lead = 0.f; Rate = 1.f;
	}

	// ---- the board hurries; on the way back the story finally walks the player itself
	SinceLine += Dt;
	const bool bLag = (Phase == EOtlivPhase::Out && Rate < 0.5f) || (Phase == EOtlivPhase::Return && Rate < 0.7f && !bAuto);
	LagTime = bLag ? FMath::Min(LagTime + Dt, 40.f) : FMath::Max(0.f, LagTime - 2.f * Dt);
	// (a line only while he is still behind: once he has caught up, the board keeps quiet)
	if (Phase == EOtlivPhase::Out && bLag && LagTime > 12.f && SinceLine > 18.f) { Hurry(false, TEXT("lagging on the way out")); }
	if (Phase == EOtlivPhase::Return)
	{
		if (bLag && LagTime > 6.f && SinceLine > 16.f) { Hurry(true, TEXT("lagging on the way back")); }
		if (LagTime > 22.f && !bAuto) { bAuto = true; Log(TEXT("auto: the story walks the player to the ship"), true); }
	}

	// ---- look: the mouse turns the body. At the moments the player must not miss (the "ridge", the measurement of the
	// wave) the head is turned softly to where the story looks and the lens zooms in; the body - the direction of the
	// steps - stays the player's, and after the moment the head comes back.
	float DX = 0.f, DY = 0.f;
	PC->GetInputMouseDelta(DX, DY);
	const int32 R = Row(S);
	Attn = FMath::FInterpConstantTo(Attn, bAttn ? 1.f : 0.f, Dt, 0.9f);
	const float Sens = LookSens * (1.f - 0.7f * Attn);
	WalkYawT += DX * Sens;
	WalkPitchT = FMath::Clamp(WalkPitchT + DY * Sens, -80.f, 80.f);
	if (Attn > 0.f)
	{
		HeadYaw += FMath::FindDeltaAngleDegrees(WalkYawT + HeadYaw, Col(S, 4));
		HeadPitch = Col(S, 5) - WalkPitchT;
	}
	else { HeadYaw = 0.f; HeadPitch = 0.f; }

	// ---- movement: WASD / arrows relative to the view; the bot and the "auto" mode follow the path
	FVector2D In(0.f, 0.f);
	if (PC->IsInputKeyDown(EKeys::W) || PC->IsInputKeyDown(EKeys::Up)) { In.X += 1.f; }
	if (PC->IsInputKeyDown(EKeys::S) || PC->IsInputKeyDown(EKeys::Down)) { In.X -= 1.f; }
	if (PC->IsInputKeyDown(EKeys::D) || PC->IsInputKeyDown(EKeys::Right)) { In.Y += 1.f; }
	if (PC->IsInputKeyDown(EKeys::A) || PC->IsInputKeyDown(EKeys::Left)) { In.Y -= 1.f; }
	const float YawRad = FMath::DegreesToRadians(BodyYaw);
	const FVector2D Fwd(FMath::Cos(YawRad), FMath::Sin(YawRad)), Right(-Fwd.Y, Fwd.X);
	FVector2D Dir = Fwd * In.X + Right * In.Y;
	if (Dir.SizeSquared() > 1.f) { Dir.Normalize(); }

	const bool bPathPhase = Phase == EOtlivPhase::Out || Phase == EOtlivPhase::Return;
	bool bFollow = bAuto;
	if (Bot == EBot::Follow) { bFollow = bFollow || bPathPhase; }
	if (Bot == EBot::Lazy) { bFollow = bFollow || Phase == EOtlivPhase::Out; }
	if (Bot == EBot::Side && Phase == EOtlivPhase::Out)
	{
		// test of the soft boundary: after 150 s of the story walk 60 s straight away from the path, then follow again
		if (S > 150.0 && SideTime < 60.f) { SideTime += Dt; Dir = FVector2D(-0.7785f, 0.6277f); WalkYawT += FMath::FindDeltaAngleDegrees(WalkYawT, 141.f) * FMath::Min(1.f, 3.f * Dt); }
		else { bFollow = true; }
	}
	if (Bot != EBot::None && Phase == EOtlivPhase::Wreck)        // at the wreck the bot stands and looks where the story looks
	{
		WalkYawT += FMath::FindDeltaAngleDegrees(WalkYawT, OtlivRoute::Rows[R][4]) * FMath::Min(1.f, 2.5f * Dt);
		WalkPitchT += (OtlivRoute::Rows[R][5] - WalkPitchT) * FMath::Min(1.f, 2.5f * Dt);
	}
	if (bFollow)
	{
		Dir = Ahead(Pos, 300.f);
		if (Bot != EBot::None)        // the bot also looks where it goes (unless the story turns its head)
		{
			const float To = FMath::RadiansToDegrees(FMath::Atan2(Dir.Y, Dir.X));
			WalkYawT += FMath::FindDeltaAngleDegrees(WalkYawT, To) * FMath::Min(1.f, 2.5f * Dt) * (1.f - Attn);
		}
	}

	// ---- the soft boundary of the walking zone: steps outward fade to nothing over the margin
	FVector2D N;
	const float Out = ZoneDist(Pos, N);
	if (Out > 0.f)
	{
		OutTime += Dt;
		const float Outward = FMath::Max(0.f, FVector2D::DotProduct(Dir, N));
		Dir -= N * Outward * FMath::Clamp(Out / OtlivRoute::Soft, 0.f, 1.f);
		if (OutTime > 2.f && SinceLine > 18.f)
		{
			Hurry(Phase == EOtlivPhase::Return, TEXT("edge of the walking zone"));
		}
	}
	else { OutTime = 0.f; }

	M->MaxWalkSpeed = Phase == EOtlivPhase::Return ? (bAuto ? 620.f : 560.f) : (Phase == EOtlivPhase::Wreck ? 220.f : 260.f);
	if (!Dir.IsNearlyZero()) { P->AddMovementInput(FVector(Dir.X, Dir.Y, 0.f), 1.f, true); }

	// ---- the view follows smoothly (steps of the floor do not jerk the eyes)
	const float KL = 1.f - FMath::Exp(-12.f * Dt);
	BodyYaw += (WalkYawT - BodyYaw) * KL;
	BodyPitch += (WalkPitchT - BodyPitch) * KL;
	const float A = FMath::SmoothStep(0.f, 1.f, Attn);
	WalkYaw = BodyYaw + HeadYaw * A;
	WalkPitch = FMath::Clamp(BodyPitch + HeadPitch * A, -85.f, 85.f);
	EyeZ = FMath::FInterpTo(EyeZ, Pos.Z + AOtlivPawn::EyeUp, Dt, 9.f);

	// ---- steps on the water
	const float Speed = P->GetVelocity().Size2D();
	StepDist += Speed * Dt;
	const float Stride = Speed > 350.f ? 110.f : 72.f;
	if (StepDist >= Stride && Speed > 30.f)
	{
		StepDist = 0.f; ++StepNo;
		const bool bMetal = P->Feet() > 5.f;                       // the ramp and the airlock: no water under the feet
		if (!bMetal)
		{
			const FVector V = P->GetVelocity().GetSafeNormal2D();
			const float Lat = (StepNo & 1) ? 17.f : -17.f;
			Steps.Add(FLinearColor(Pos.X - V.Y * Lat, Pos.Y + V.X * Lat, float(S), 0.55f + 0.8f * FMath::FRand()));
			if (Steps.Num() > 6) { Steps.RemoveAt(0); }
		}
		StepSound(Speed > 350.f, bMetal);
	}
	TickRings();
}

void AOtlivStory::TickRings()
{
	if (!MPC) { return; }
	static const FName Names[8] = { TEXT("Ring0"), TEXT("Ring1"), TEXT("Ring2"), TEXT("Ring3"), TEXT("Ring4"), TEXT("Ring5"), TEXT("Ring6"), TEXT("Ring7") };
	// the sequence has just written the recorded rings: keep the drone's downwash (strength 0.35), replace the recorded steps
	TArray<FLinearColor, TInlineAllocator<8>> OutRings;
	for (int32 i = 0; i < 8; ++i)
	{
		const FLinearColor V = UKismetMaterialLibrary::GetVectorParameterValue(this, MPC, Names[i]);
		if (FMath::Abs(V.A - 0.35f) < 0.005f && V.B > -50.f && OutRings.Num() < 2) { OutRings.Add(V); }
	}
	for (const FLinearColor& St : Steps) { if (OutRings.Num() < 8 && S - St.B < 6.0) { OutRings.Add(St); } }
	for (int32 i = 0; i < 8; ++i)
	{
		UKismetMaterialLibrary::SetVectorParameterValue(this, MPC, Names[i], i < OutRings.Num() ? OutRings[i] : FLinearColor(0.f, 0.f, -100.f, 0.f));
	}
}

// ---------------------------------------------------------------- collision

void AOtlivStory::AddBox(const FVector& Center, const FVector& Extent, const FRotator& Rot)
{
	UBoxComponent* B = NewObject<UBoxComponent>(this);
	B->SetupAttachment(RootComponent);
	B->SetBoxExtent(Extent, false);
	B->SetRelativeLocationAndRotation(Center, Rot);
	B->SetCollisionProfileName(TEXT("BlockAll"));
	B->SetCanEverAffectNavigation(false);
	B->SetHiddenInGame(true);
	B->RegisterComponent();
	Boxes.Add(B);
}

void AOtlivStory::SetupCollision()
{
	// meshes: only the hull, the landing gear and the wreck stay solid
	int32 Kept = 0, Off = 0;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		AActor* A = *It;
		if (A == this || A->IsA<APawn>()) { continue; }
		TInlineComponentArray<UPrimitiveComponent*> Prims(A);
		for (UPrimitiveComponent* C : Prims)
		{
			bool bKeep = false;
			if (const UStaticMeshComponent* SM = Cast<UStaticMeshComponent>(C))
			{
				if (const UStaticMesh* Mesh = SM->GetStaticMesh())
				{
					const FString Name = Mesh->GetName();
					for (const TCHAR* Pre : GSolid) { if (Name.StartsWith(Pre)) { bKeep = true; } }
					for (const TCHAR* Pre : GNotSolid) { if (Name.StartsWith(Pre)) { bKeep = false; } }
				}
			}
			if (bKeep) { C->SetCollisionProfileName(TEXT("BlockAll")); C->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics); ++Kept; }
			else if (C->GetCollisionEnabled() != ECollisionEnabled::NoCollision) { C->SetCollisionEnabled(ECollisionEnabled::NoCollision); ++Off; }
		}
	}
	// boxes, cm, world = ship space (the ship rests at the origin, nose to +X, while the player walks)
	AddBox(FVector(0.f, 0.f, -50.f), FVector(40000.f, 40000.f, 50.f));                       // the seabed
	AddBox(FVector(8.f, 0.f, 156.f), FVector(208.f, 70.f, 10.f));                            // airlock floor, top at 1.66 m
	AddBox(FVector(8.f, 80.f, 266.f), FVector(208.f, 10.f, 100.f));                          // airlock side walls
	AddBox(FVector(8.f, -80.f, 266.f), FVector(208.f, 10.f, 100.f));
	AddBox(FVector(226.f, 0.f, 266.f), FVector(10.f, 90.f, 100.f));                          // the cockpit door stays the story's
	AddBox(FVector(-204.f, 63.5f, 266.f), FVector(4.f, 16.5f, 100.f));                       // bulkhead beside the hatch
	AddBox(FVector(-204.f, -63.5f, 266.f), FVector(4.f, 16.5f, 100.f));
	AddBox(FVector(-331.f, 85.f, 180.f), FVector(131.f, 5.f, 180.f));                        // walls of the ramp niche
	AddBox(FVector(-331.f, -85.f, 180.f), FVector(131.f, 5.f, 180.f));
	// the ramp: a slab from the hinge (x -2.00 m, z 1.40 m) down to the ground (x -5.03 m), 24.8 degrees
	AddBox(FVector(-347.3f, 0.f, 60.9f), FVector(166.9f, 75.f, 10.f), FRotator(24.8f, 0.f, 0.f));
	Log(FString::Printf(TEXT("collision: %d solid meshes, %d switched off, %d boxes"), Kept, Off, Boxes.Num()), true);
}

// ---------------------------------------------------------------- the log

void AOtlivStory::Log(const FString& Line, bool bFlush)
{
	LogBuf += FString::Printf(TEXT("%7.1f  %6.1f  %s\r\n"), FPlatformTime::Seconds() - LogT0, S, *Line);
	if ((bFlush || LogBuf.Len() > 4000) && !LogFile.IsEmpty())
	{
		FFileHelper::SaveStringToFile(LogBuf, *LogFile, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(), FILEWRITE_Append);
		LogBuf.Reset();
	}
}

void AOtlivStory::TickLog(float RealDt)
{
	++Frames;
	const float Ms = RealDt * 1000.f;
	WorstMs = FMath::Max(WorstMs, Ms);
	if (Ms > 150.f && Hitches < 300 && FPlatformTime::Seconds() - LogT0 > 3.0)
	{
		++Hitches;
		Log(FString::Printf(TEXT("hitch: frame %d ms (%s)"), FMath::RoundToInt(Ms), PhaseName(Phase)), true);
	}
	const double Now = FPlatformTime::Seconds();
	if (Now >= LogNext)
	{
		const FVector P = Pawn.IsValid() ? Pawn->GetActorLocation() : FVector::ZeroVector;
		FString Line = FString::Printf(TEXT("%s rate %.2f, %.1f fps, worst frame %d ms"), PhaseName(Phase), Rate, Frames / 10.f, FMath::RoundToInt(WorstMs));
		if (IsWalking()) { Line += FString::Printf(TEXT(", lead %.1f m, at (%.1f, %.1f, %.2f) m%s"), Lead / 100.f, P.X / 100.f, P.Y / 100.f, P.Z / 100.f, bAuto ? TEXT(", auto") : TEXT("")); }
		Log(Line, true);
		Frames = 0; WorstMs = 0.f; LogNext = Now + 10.0;
	}
}

// ---------------------------------------------------------------- every frame

void AOtlivStory::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const double Now = FPlatformTime::Seconds();
	const float RealDt = float(FMath::Clamp(Now - LastReal, 0.0, 5.0));
	LastReal = Now;
	if (!bClockSet) { FindSequence(); }
	if (!Pawn.IsValid())
	{
		if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
		{
			if (AOtlivPawn* P = Cast<AOtlivPawn>(PC->GetPawn()))
			{
				Pawn = P;
				P->GetCharacterMovement()->DisableMovement();
				if (UCharacterMovementComponent* M = P->GetCharacterMovement()) { M->AddTickPrerequisiteActor(this); }
			}
		}
	}

	if (Phase == EOtlivPhase::Story0 && S >= OtlivRoute::SGive && Pawn.IsValid())
	{
		if (S >= OtlivRoute::STake) { SetPhase(EOtlivPhase::Story1); } else { BeginWalk(); }
	}
	if (IsWalking()) { TickWalk(FMath::Min(RealDt, 0.1f)); } else { Rate = 1.f; }

	S = FMath::Min(S + double(RealDt) * Rate, SEnd);
	if (Phase == EOtlivPhase::Return)
	{
		// the story does not go on without the player: it waits at the top of the ramp until he is inside
		const bool bIn = InAirlock();
		if (S >= OtlivRoute::STake && !bIn) { S = OtlivRoute::STake; }
		if (S >= OtlivRoute::STake && bIn) { EndWalk(); }
	}
	if (Phase == EOtlivPhase::Story1 && BackAlpha < 1.f) { BackAlpha = FMath::Min(1.f, BackAlpha + RealDt / 1.5f); }
	bool bFocus = false;
	for (const float* W : GFocus) { if (S >= W[0] && S <= W[1]) { bFocus = true; } }
	Focus = FMath::FInterpConstantTo(Focus, (bFocus && !IsWalking()) ? 1.f : 0.f, FMath::Min(RealDt, 0.1f), 1.f);

	// frames for the review (tests)
	for (int32 i = 0; i < Shots.Num(); ++i)
	{
		if (S >= Shots[i])
		{
			const FString F = FPaths::Combine(FPaths::GetPath(LogFile), TEXT("otliv_shots"), FString::Printf(TEXT("s_%04d.png"), FMath::RoundToInt(Shots[i])));
			FScreenshotRequest::RequestScreenshot(F, false, false);
			Shots.RemoveAt(i);
			break;
		}
	}
	TickSound(RealDt);
	TickLog(RealDt);
}
