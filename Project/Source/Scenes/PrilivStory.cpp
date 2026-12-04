#include "PrilivStory.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "OtlivLook.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/LightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/PlayerController.h"
#include "EngineUtils.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"
#include "Styling/CoreStyle.h"
#include "UnrealClient.h"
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
	const TCHAR* GPrilivBuild = TEXT("Priliv draft 1");
	const float GHeadYaw = 40.f, GHeadDown = 50.f, GHeadUp = 35.f;      // the head inside the helmet, from the body (director 2026-12-01: 55, at 70 the quilted wall of the helmet fills half the frame)
}

void APrilivStory::LookLimits(float& YMin, float& YMax, float& PMin, float& PMax) const
{
	if (bHold) { YMin = Anchor - GHeadYaw; YMax = Anchor + GHeadYaw; PMin = AnchorP - GHeadDown; PMax = AnchorP + GHeadUp; }
	else { YMin = -150.f; YMax = 150.f; PMin = -70.f; PMax = 80.f; }
}

void APrilivStory::LayTube(const TArray<TWeakObjectPtr<UStaticMeshComponent>>& Segs, const FVector& A, const FVector& B, float Sag, bool bShow)
{
	const FVector D = B - A;
	FVector Down = -FVector::CrossProduct(FVector::CrossProduct(D, FVector(0.f, 0.f, 1.f)), D).GetSafeNormal();
	if (Down.IsNearlyZero()) { Down = FVector(1.f, 0.f, 0.f); }
	const int32 N = Segs.Num();
	const float TubeLen = FMath::Max(TubeBox.Max.Z - TubeBox.Min.Z, 0.01f), TubeR = FMath::Max(TubeBox.Max.X, 0.001f);
	for (int32 i = 0; i < N; ++i)
	{
		UStaticMeshComponent* M = Segs[i].Get();
		if (!M) { continue; }
		const float U0 = float(i) / N, U1 = float(i + 1) / N;
		const FVector P0 = A + D * U0 + Down * (Sag * 4.f * U0 * (1.f - U0));
		const FVector P1 = A + D * U1 + Down * (Sag * 4.f * U1 * (1.f - U1));
		const FVector Dir = P1 - P0;
		const FQuat R = FRotationMatrix::MakeFromZ(Dir.GetSafeNormal()).ToQuat();
		const FVector Sc(1.0f / TubeR, 1.0f / TubeR, (Dir.Size() + 0.4f) / TubeLen);
		M->SetWorldTransform(FTransform(R, P0 - R.RotateVector(FVector(0.f, 0.f, TubeBox.Min.Z * Sc.Z)), Sc));
		M->SetVisibility(bShow);
	}
}

void APrilivStory::TickTether()
{
	AActor* A0 = TetherStart.Get(); AActor* B0 = TetherEnd.Get();
	if (!A0 || !B0 || TetherSegs.Num() == 0) { return; }
	const FVector A = A0->GetActorLocation();
	if (TetherLen > 1.f && !bTetherCut) { TetherLenLast = TetherLen; }
	if (!bTetherCut && TetherLen <= 0.f && S > 300.0)          // the table says 0 from the break on: the end lets go
	{
		bTetherCut = true; TetherCutAt = S; CutEndRel = B0->GetActorLocation() - A;
		Log(TEXT("tether: broken"));
	}
	const float L = TetherLenLast;
	FVector B = B0->GetActorLocation();
	float Wobble = 0.f;
	if (bTetherCut)        // the free end whips slowly round the reel and floats away with the suit
	{
		const float Wt = float(S - TetherCutAt);
		const FQuat Q(FVector(0.3f, 0.2f, 1.f).GetSafeNormal(), 0.9f * FMath::Sin(Wt * 1.3f) * FMath::Exp(-Wt / 5.f) + 0.12f * Wt);
		B = A + Q.RotateVector(CutEndRel.GetSafeNormal() * L * 0.82f);
		Wobble = 6.f * FMath::Sin(Wt * 2.1f) * FMath::Exp(-Wt / 4.f);
	}
	const FVector D = B - A;
	const float Dl = D.Size();
	const float Sag = (Dl < L ? FMath::Sqrt(0.375f * Dl * (L - Dl)) : 0.f) + Wobble;
	LayTube(TetherSegs, A, B, Sag, !bNoTether);
	// A: from the reel on the chest up to the left fist while it holds the tether (B then runs back along the arm, unseen)
	if (AActor* Rl = TetherReel.Get())
	{
		const FVector R0 = Rl->GetActorLocation();
		const float Da = FVector::Dist(R0, A);
		LayTube(TetherSegsA, R0, A, 0.25f * FMath::Sqrt(Da), !bNoTether && Da > 12.f && !bTetherCut);
	}
	if (S >= TetherNextLog && S > 120.0 && S < 420.0 && TetherSegs.Num() > 0)      // where the pieces are: a check of the tether, every 5 s
	{
		TetherNextLog = S + 5.0;
		UStaticMeshComponent* M0 = TetherSegs[0].Get();
		const FVector Cl = Cam.IsValid() ? Cam->GetActorLocation() : FVector::ZeroVector;
		Log(FString::Printf(TEXT("tether: A %s B %s len %.0f sag %.0f | piece0 %s scale %s vis %d hidden %d mesh %d | cam %s"), *A.ToCompactString(), *B.ToCompactString(),
			L, Sag, M0 ? *M0->GetComponentLocation().ToCompactString() : TEXT("-"), M0 ? *M0->GetComponentScale().ToCompactString() : TEXT("-"),
			M0 && M0->IsVisible() ? 1 : 0, M0 && M0->GetOwner() && M0->GetOwner()->IsHidden() ? 1 : 0, M0 && M0->GetStaticMesh() ? 1 : 0, *Cl.ToCompactString()));
	}
}

APrilivStory::APrilivStory()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

APrilivStory* APrilivStory::Get(const UObject* WorldContext)
{
	if (const UWorld* W = WorldContext ? WorldContext->GetWorld() : nullptr)
	{
		for (TActorIterator<APrilivStory> It(W); It; ++It) { return *It; }
	}
	return nullptr;
}

void APrilivStory::LoadTable()
{
	const FString Dir = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Scene2"), TEXT("Data"));
	TArray<FString> Lines;
	TArray<uint8> Bytes;
	if (!FFileHelper::LoadFileToStringArray(Lines, *FPaths::Combine(Dir, TEXT("priliv.txt"))) || Lines.Num() < 2
		|| !FFileHelper::LoadFileToArray(Bytes, *FPaths::Combine(Dir, TEXT("priliv.bin"))))
	{
		Log(TEXT("error: the table of the scene is not found (Content/Scene2/Data)"));
		return;
	}
	TArray<FString> Head;
	Lines[0].ParseIntoArrayWS(Head);
	if (Head.Num() < 4) { Log(TEXT("error: bad head of the table")); return; }
	Rows = FCString::Atoi(*Head[0]); Cols = FCString::Atoi(*Head[1]); Dt = FCString::Atof(*Head[2]); T0 = FCString::Atof(*Head[3]);
	if (Rows < 2 || Cols < 1 || Bytes.Num() != Rows * Cols * int32(sizeof(float))) { Log(TEXT("error: the size of the table does not match")); return; }
	Data.SetNumUninitialized(Rows * Cols);
	FMemory::Memcpy(Data.GetData(), Bytes.GetData(), Bytes.Num());
	Row.SetNumZeroed(Cols);
	int32 Col = 0;
	for (int32 i = 1; i < Lines.Num(); ++i)
	{
		TArray<FString> P;
		Lines[i].ParseIntoArrayWS(P);
		if (P.Num() < 2 || P[0].Len() < 3) { continue; }
		if (P[0][0] == TEXT('C'))
		{
			Chapters.Add({ FCString::Atof(*P[1]), P[0].Mid(2).Replace(TEXT("_"), TEXT(" ")), false });
			continue;
		}
		FChan C;
		C.Kind = P[0][0]; C.Name = FName(*P[0].Mid(2)); C.Col = Col; C.Num = FCString::Atoi(*P[1]);
		Col += C.Num;
		Chans.Add(C);
	}
	bTable = (Col == Cols);
	Log(FString::Printf(TEXT("table: %d rows, %d columns, %d channels%s"), Rows, Cols, Chans.Num(), bTable ? TEXT("") : TEXT(" - columns do not add up")));
}

void APrilivStory::Bind()
{
	TMap<FName, AActor*> ByTag;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		for (const FName& T : It->Tags) { ByTag.Add(T, *It); }
	}
	int32 Missing = 0;
	for (FChan& C : Chans)
	{
		if (C.Kind == TEXT('T') || C.Kind == TEXT('K') || C.Kind == TEXT('H') || C.Kind == TEXT('L'))
		{
			AActor** A = ByTag.Find(C.Name);
			if (!A) { ++Missing; Log(FString::Printf(TEXT("warning: no actor with the tag %s"), *C.Name.ToString())); continue; }
			C.Actor = *A;
			if (C.Kind == TEXT('L')) { C.Light = (*A)->FindComponentByClass<ULightComponent>(); }
		}
	}
	auto Find = [&ByTag](const TCHAR* Tag) -> AActor* { AActor** A = ByTag.Find(FName(Tag)); return A ? *A : nullptr; };
	Cam = Find(TEXT("CAM")); Suit = Find(TEXT("SuitRoot")); Celestial = Find(TEXT("Celestial"));
	if (AActor* A = Find(TEXT("SkyLight"))) { Sky = A->FindComponentByClass<USkyLightComponent>(); }
	TetherStart = Find(TEXT("TetherGrip")); TetherEnd = Find(TEXT("TetherHook"));
	TetherReel = Find(TEXT("TetherReel"));
	TetherSegs.Reset(); TetherSegsA.Reset();
	for (int32 i = 0; i < 8; ++i)
	{
		for (int32 k = 0; k < 2; ++k)
		{
			if (AActor* A = Find(*(k == 0 ? FString::Printf(TEXT("TetherSeg%d"), i) : FString::Printf(TEXT("TetherSegA%d"), i))))
			{
				if (UStaticMeshComponent* M = A->FindComponentByClass<UStaticMeshComponent>())
				{
					(k == 0 ? TetherSegs : TetherSegsA).Add(M);
					if (M->GetStaticMesh()) { TubeBox = M->GetStaticMesh()->GetBoundingBox(); }
				}
			}
		}
	}
	bNoTether = FParse::Param(FCommandLine::Get(), TEXT("NoTether"));           // checks of the frame rate: the run without it
	Log(FString::Printf(TEXT("tether: %d pieces, ends %d%d%s"), TetherSegs.Num(), TetherStart.IsValid() ? 1 : 0, TetherEnd.IsValid() ? 1 : 0, bNoTether ? TEXT(", off for the check") : TEXT("")));
	for (TActorIterator<APostProcessVolume> It(GetWorld()); It; ++It) { PPV = *It; break; }
	MPC = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Scene2/MPC_Priliv.MPC_Priliv"));
	Log(FString::Printf(TEXT("bound: camera %d, suit %d, celestial %d, parameters %d, missing actors %d"), Cam.IsValid() ? 1 : 0, Suit.IsValid() ? 1 : 0,
		Celestial.IsValid() ? 1 : 0, MPC ? 1 : 0, Missing));
}

void APrilivStory::BeginPlay()
{
	Super::BeginPlay();
	LogFile = FPaths::Combine(GIsEditor ? FPaths::ProjectSavedDir() : FPaths::RootDir(), TEXT("priliv_log.txt"));
	LogT0 = LastReal = FPlatformTime::Seconds();
	LogNext = LogT0 + 10.0;
	const FString Head = FString::Printf(TEXT("%s\r\nvideo: %s, %d x %d\r\ncolumns: seconds since start, story clock, event\r\n"),
		GPrilivBuild, *GRHIAdapterName, GSystemResolution.ResX, GSystemResolution.ResY);
	FFileHelper::SaveStringToFile(Head, *LogFile, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	// the helmet of the suit is 14-20 cm from the eye: the near plane of the camera must be closer (scene 1 keeps its own)
	GNearClippingPlane = 3.f;
	LoadTable();
	Bind();
	S = T0;
	const TCHAR* Cmd = FCommandLine::Get();
	FString ShotS;
	float Start = 0.f;
	FParse::Value(Cmd, TEXT("Shots="), ShotS, false);
	if (FParse::Value(Cmd, TEXT("StoryStart="), Start) && Start > 0.f)
	{
		S = Start;
		for (FChapter& C : Chapters) { C.bDone = C.Time < Start; }
		Log(FString::Printf(TEXT("test: start=%.1f"), Start));
	}
	TArray<FString> Parts;
	ShotS.ParseIntoArray(Parts, TEXT(","));
	for (const FString& P : Parts) { Shots.Add(FCString::Atof(*P)); }
	// the title: white letters over the black screen at the end. "PRILIV" in Russian, written by codes so that the
	// source file stays plain ASCII
	if (GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->AddViewportWidgetContent(
			SAssignNew(TitleRoot, SOverlay)
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
			[
				SAssignNew(TitleText, STextBlock)
				.Text(FText::FromString(TEXT("П Р И Л И В")))
				.Font(FCoreStyle::GetDefaultFontStyle("Light", 54))
				.ColorAndOpacity(FLinearColor(1.f, 1.f, 1.f, 0.f))
			]
			// the helmet's readouts: small, calm, one colour, at the lower edge of the visor - not a screen over the picture
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(FMargin(0.f, 0.f, 260.f, 34.f))
			[
				SAssignNew(HudText, STextBlock)
				.Font(FCoreStyle::GetDefaultFontStyle("Regular", 10))
				.ColorAndOpacity(FLinearColor(0.78f, 0.84f, 0.78f, 0.f))
			], 10);
	}
	InitSound();
}

void APrilivStory::EndPlay(const EEndPlayReason::Type Reason)
{
	Log(TEXT("end"));
	if (TitleRoot.IsValid() && GEngine && GEngine->GameViewport) { GEngine->GameViewport->RemoveViewportWidgetContent(TitleRoot.ToSharedRef()); }
	TitleRoot.Reset(); TitleText.Reset(); HudText.Reset();
	Super::EndPlay(Reason);
}

void APrilivStory::Apply()
{
	// the row of the table at the story clock: a blend of the two nearest rows
	const float F = FMath::Clamp(float((S - T0) / Dt), 0.f, float(Rows - 1));
	const int32 I0 = FMath::Min(int32(F), Rows - 2);
	const float K = F - I0;
	const float* A = &Data[I0 * Cols];
	const float* B = A + Cols;
	for (int32 i = 0; i < Cols; ++i) { Row[i] = A[i] + (B[i] - A[i]) * K; }

	for (FChan& C : Chans)
	{
		const float* V = &Row[C.Col];
		switch (C.Kind)
		{
		case TEXT('T'):
			if (AActor* Ac = C.Actor.Get())
			{
				if (USceneComponent* R = Ac->GetRootComponent())
				{
					R->SetRelativeLocationAndRotation(FVector(V[0], V[1], V[2]), FQuat(V[3], V[4], V[5], V[6]).GetNormalized());
				}
			}
			break;
		case TEXT('K'):
			if (AActor* Ac = C.Actor.Get()) { if (USceneComponent* R = Ac->GetRootComponent()) { R->SetRelativeScale3D(FVector(V[0])); } }
			break;
		case TEXT('H'):
			{
				// not blended: the state of the nearer row
				const int8 Vis = (K < 0.5f ? A[C.Col] : B[C.Col]) > 0.5f ? 1 : 0;
				if (Vis != C.LastVis)
				{
					C.LastVis = Vis;
					if (AActor* Ac = C.Actor.Get()) { if (USceneComponent* R = Ac->GetRootComponent()) { R->SetVisibility(Vis != 0, true); } }
				}
			}
			break;
		case TEXT('P'):
			if (MPC) { UKismetMaterialLibrary::SetScalarParameterValue(this, MPC, C.Name, V[0]); }
			break;
		case TEXT('V'):
			if (MPC) { UKismetMaterialLibrary::SetVectorParameterValue(this, MPC, C.Name, FLinearColor(V[0], V[1], V[2], V[3])); }
			break;
		case TEXT('L'):
			if (ULightComponent* L = C.Light.Get())
			{
				L->SetIntensity(V[0]);
				L->SetLightColor(FLinearColor(V[1], V[2], V[3]));
			}
			break;
		case TEXT('X'):
			{
				static const FName NBias(TEXT("bias")), NFade(TEXT("fade")), NWhite(TEXT("white")), NTitle(TEXT("title")), NFocus(TEXT("focus")), NRecap(TEXT("recap")), NHold(TEXT("hold")), NBody(TEXT("body")), NBodyP(TEXT("bodyp")), NTether(TEXT("tether"));
				if (C.Name == NBias) { if (APostProcessVolume* P = PPV.Get()) { P->Settings.AutoExposureBias = V[0]; } }
				else if (C.Name == NFade) { Fade = V[0]; }
				else if (C.Name == NWhite) { White = V[0]; }
				else if (C.Name == NTitle) { Title = V[0]; }
				else if (C.Name == NFocus) { Focus = V[0]; }
				else if (C.Name == NHold) { bHold = (K < 0.5f ? A[C.Col] : B[C.Col]) > 0.5f; }
				else if (C.Name == NBody) { Anchor = V[0]; }
				else if (C.Name == NBodyP) { AnchorP = V[0]; }
				else if (C.Name == NTether) { TetherLen = V[0]; }
				else if (C.Name == NRecap)
				{
					const int32 N = FMath::RoundToInt(K < 0.5f ? A[C.Col] : B[C.Col]);
					if (N != Recap) { Recap = N; if (USkyLightComponent* Sk = Sky.Get()) { Sk->RecaptureSky(); } }
				}
			}
			break;
		default: break;
		}
	}
}

void APrilivStory::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const double Now = FPlatformTime::Seconds();
	const float RealDt = float(FMath::Clamp(Now - LastReal, 0.0, 5.0));
	LastReal = Now;
	if (!bTable) { TickLog(RealDt); return; }
	const double SEnd = T0 + double(Rows - 1) * Dt;
	// a long frame does not make the story jump
	S = FMath::Min(S + double(FMath::Min(RealDt, 0.25f)), SEnd);
	Apply();

	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (AActor* C = Cam.Get())
	{
		if (PC && !bView) { PC->SetViewTarget(C); bView = true; }
		// the sky, the Earth and the Moon stay around the viewer: no parallax on thousands of kilometres
		if (AActor* Ce = Celestial.Get()) { Ce->SetActorLocation(C->GetActorLocation()); }
		// the helmet is fixed on the body. While the hands hold the rail the station holds the body: the table gives the body
		// against the story camera (the head's own turn inside the helmet), the mouse turns only the head (LookLimits), so the
		// rim of the helmet moves in the frame. In free flight (after the tether breaks) the body turns with the look.
		BodyOff = bHold ? Anchor : LookYaw;
		if (AActor* Su = Suit.Get())
		{
			const FQuat Cq = C->GetActorQuat();
			const FQuat Bq = bHold ? Cq * FRotator(-AnchorP, -Anchor, 0.f).Quaternion().Inverse() : Cq * FRotator(LookPitch, LookYaw, 0.f).Quaternion();
			Su->SetActorLocationAndRotation(C->GetActorLocation(), Bq);
		}
		TickTether();
	}
	if (PC && PC->PlayerCameraManager)
	{
		const bool bWhite = White > 0.004f;
		PC->PlayerCameraManager->SetManualCameraFade(bWhite ? FMath::Max(White, Fade) : Fade, bWhite ? FLinearColor::White : FLinearColor::Black, false);
	}
	if (TitleText.IsValid()) { TitleText->SetColorAndOpacity(FLinearColor(1.f, 1.f, 1.f, Title)); }
	if (HudText.IsValid())
	{
		// pressure, oxygen (it goes down slowly), the mission clock; from 8:37 a quiet sign: an object on our course
		const float Sf = float(S);
		const int32 Clock = 3 * 3600 + 41 * 60 + 12 + FMath::Max(0, int32(Sf));
		const int32 O2 = FMath::RoundToInt(92.f - 8.f * FMath::Clamp(Sf / 540.f, 0.f, 1.f) - (Sf > 395.f ? 3.f : 0.f));
		FString Txt = FString::Printf(TEXT("29,6 кПа     O₂ %d %%     %02d:%02d:%02d"), O2, Clock / 3600, (Clock / 60) % 60, Clock % 60);
		if (Sf >= 517.f) { Txt += TEXT("     ▲"); }
		const float Vis = (1.f - Fade) * (1.f - FMath::Clamp(White * 2.f, 0.f, 1.f)) * (Sf < 536.9f ? 1.f : 0.f);
		HudText->SetText(FText::FromString(Txt));
		HudText->SetColorAndOpacity(FLinearColor(0.78f, 0.84f, 0.78f, 0.42f * Vis));
	}

	for (FChapter& C : Chapters)
	{
		if (!C.bDone && S >= C.Time) { C.bDone = true; Log(FString::Printf(TEXT("phase: %s"), *C.Name)); }
	}
	// frames for the review (tests)
	for (int32 i = 0; i < Shots.Num(); ++i)
	{
		if (S >= Shots[i])
		{
			const FString F = FPaths::Combine(FPaths::GetPath(LogFile), TEXT("priliv_shots"), FString::Printf(TEXT("s_%04d.png"), FMath::RoundToInt(Shots[i])));
			FScreenshotRequest::RequestScreenshot(F, true, false);      // with the screen layer: the title and the helmet's readouts
			Shots.RemoveAt(i);
			break;
		}
	}
	TickSound(RealDt);
	TickLog(RealDt);
}

void APrilivStory::Log(const FString& Line)
{
	const FString Text = FString::Printf(TEXT("%8.1f %8.1f  %s\r\n"), float(FPlatformTime::Seconds() - LogT0), float(S), *Line);
	FFileHelper::SaveStringToFile(Text, *LogFile, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(), FILEWRITE_Append);
}

void APrilivStory::TickLog(float RealDt)
{
	++Frames;
	const float Ms = RealDt * 1000.f;
	WorstMs = FMath::Max(WorstMs, Ms);
	if (Ms > 150.f && Hitches < 300 && FPlatformTime::Seconds() - LogT0 > 3.0)
	{
		++Hitches;
		Log(FString::Printf(TEXT("hitch: frame %d ms"), FMath::RoundToInt(Ms)));
	}
	const double Now = FPlatformTime::Seconds();
	if (Now >= LogNext)
	{
		Log(FString::Printf(TEXT("%.1f fps, worst frame %d ms"), Frames / 10.f, FMath::RoundToInt(WorstMs)));
		Frames = 0; WorstMs = 0.f; LogNext = Now + 10.0;
	}
}

// ---------------------------------------------------------------- the game mode of the level L_Priliv

APrilivGameMode::APrilivGameMode()
{
	PlayerControllerClass = AOtlivPlayerController::StaticClass();      // the same free look as in scene 1
	DefaultPawnClass = nullptr;
}

void APrilivGameMode::StartPlay()
{
	GetWorld()->SpawnActor<APrilivStory>();
	Super::StartPlay();
}
