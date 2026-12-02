#include "OtlivLook.h"
#include "OtlivWalk.h"
#include "PrilivStory.h"
#include "Camera/PlayerCameraManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

UOtlivLookModifier::UOtlivLookModifier()
{
	Priority = 200;          // after everything else: the look is the last turn of the view
	AlphaInTime = 0.f;
	AlphaOutTime = 0.f;
	// for checks without a mouse:  Scenes.exe -LookYaw=60 -LookPitch=10 ; sensitivity:  -LookSens=0.08
	FParse::Value(FCommandLine::Get(), TEXT("LookYaw="), TargetYaw);
	FParse::Value(FCommandLine::Get(), TEXT("LookPitch="), TargetPitch);
	FParse::Value(FCommandLine::Get(), TEXT("LookSens="), DegreesPerCount);
	FParse::Value(FCommandLine::Get(), TEXT("LookBot="), BotFrom);
	FParse::Value(FCommandLine::Get(), TEXT("LookFov="), BotFov);       // scene 2 checks: a narrow lens to see a detail up close      // scene 2: the bot turns the look to the stops from this second
	Yaw = TargetYaw;
	Pitch = TargetPitch;
}

bool UOtlivLookModifier::ModifyCamera(float DeltaTime, FMinimalViewInfo& InOutPOV)
{
	if (!Story.IsValid()) { Story = AOtlivStory::Get(CameraOwner); }
	AOtlivStory* St = Story.Get();
	if (!St)
	{
		// scene 2 (no scene 1 story on the level): the head turns in the frame of the body, which may tumble in free flight
		if (!Priliv.IsValid()) { Priliv = APrilivStory::Get(CameraOwner); }
		if (APrilivStory* P = Priliv.Get())
		{
			const float Fc = FMath::SmoothStep(0.f, 1.f, P->StoryFocus());
			if (const APlayerController* PC = CameraOwner ? CameraOwner->GetOwningPlayerController() : nullptr)
			{
				float DX = 0.f, DY = 0.f;
				PC->GetInputMouseDelta(DX, DY);
				if (BotFrom > -1000.f)       // -LookBot=<second>: sharp turns to the stops, 4 s each: right, left, down, up, back
				{
					const float Ph = float(P->StoryClock()) - BotFrom;
					const int K = Ph >= 0.f ? int(Ph / 4.f) : -1;
					DX = K == 0 ? 400.f : K == 1 ? -400.f : 0.f;
					DY = K == 2 ? -400.f : K == 3 ? 400.f : 0.f;
					if (K == 4) { TargetYaw = TargetPitch = 0.f; }
				}
				float YMin, YMax, PMin, PMax;
				P->LookLimits(YMin, YMax, PMin, PMax);
				// a soft stop: over the last 15 degrees before the edge the look slows down, there is no hard wall
				auto Soft = [](float V, float D, float Lo, float Hi) { return D * FMath::Clamp((D > 0.f ? Hi - V : V - Lo) / 15.f, 0.f, 1.f); };
				const float K = DegreesPerCount * (1.f - Fc);
				TargetYaw = FMath::Clamp(TargetYaw + Soft(TargetYaw, DX * K, YMin, YMax), YMin, YMax);
				TargetPitch = FMath::Clamp(TargetPitch + Soft(TargetPitch, DY * K, PMin, PMax), PMin, PMax);
			}
			if (Fc >= 1.f) { TargetYaw = TargetPitch = 0.f; }
			Yaw = FMath::FInterpTo(Yaw, TargetYaw, DeltaTime, Smoothing);
			Pitch = FMath::FInterpTo(Pitch, TargetPitch, DeltaTime, Smoothing);
			const float Y = Yaw * (1.f - Fc), Pt = Pitch * (1.f - Fc);
			P->SetLook(Y, Pt);
			if (BotFov > 1.f) { InOutPOV.FOV = BotFov; }
			InOutPOV.Rotation = (InOutPOV.Rotation.Quaternion() * FRotator(Pt, Y, 0.f).Quaternion()).Rotator();
			return false;
		}
	}
	if (St && St->IsWalking())
	{
		// the player walks: the film camera gives the lens and the exposure, the place and the look are the player's
		InOutPOV.Location = St->WalkEye();
		InOutPOV.Rotation = St->WalkRot();
		const float Fs = St->StoryFocal(), Fw = St->WalkFocal();
		if (Fs > 1.f && Fw > 1.f)
		{
			const float T = FMath::Tan(FMath::DegreesToRadians(InOutPOV.FOV * 0.5f));
			InOutPOV.FOV = FMath::RadiansToDegrees(2.f * FMath::Atan(T * Fs / Fw));
		}
		TargetYaw = TargetPitch = Yaw = Pitch = 0.f;
		St->LastViewRot = InOutPOV.Rotation;
		return false;
	}
	// at the key moments of the story the look comes back to the story camera within a second (Focus 0 -> 1), the
	// mouse is let go; after the moment the look is free again and starts from the story's own direction
	const float Focus = St ? FMath::SmoothStep(0.f, 1.f, St->StoryFocus()) : 0.f;
	if (const APlayerController* PC = CameraOwner ? CameraOwner->GetOwningPlayerController() : nullptr)
	{
		float DX = 0.f, DY = 0.f;
		PC->GetInputMouseDelta(DX, DY);
		TargetYaw = FMath::Clamp(TargetYaw + DX * DegreesPerCount * (1.f - Focus), -YawLimit, YawLimit);
		TargetPitch = FMath::Clamp(TargetPitch + DY * DegreesPerCount * (1.f - Focus), -PitchDown, PitchUp);
	}
	if (Focus >= 1.f) { TargetYaw = TargetPitch = 0.f; }
	Yaw = FMath::FInterpTo(Yaw, TargetYaw, DeltaTime, Smoothing) ;
	Pitch = FMath::FInterpTo(Pitch, TargetPitch, DeltaTime, Smoothing);
	// yaw around the world vertical, pitch around the turned right axis; the mouse adds no roll. Turning in the camera's
	// own frame (as before) tilted the horizon whenever the story camera was pitched or rolled. The camera's own roll
	// from the story (the shake when the wave hits) stays as it is.
	FRotator R = InOutPOV.Rotation;
	R.Yaw = FRotator::NormalizeAxis(R.Yaw + Yaw * (1.f - Focus));
	R.Pitch = FMath::Clamp(FRotator::NormalizeAxis(R.Pitch) + Pitch * (1.f - Focus), -89.f, 89.f);
	InOutPOV.Rotation = R;
	if (St)
	{
		const float A = St->BackBlend();
		if (A < 1.f)        // the story has just taken the camera back: glide from the player's last view to the film camera
		{
			const float K = FMath::SmoothStep(0.f, 1.f, A);
			InOutPOV.Location = FMath::Lerp(St->BackLoc, InOutPOV.Location, K);
			InOutPOV.Rotation = FQuat::Slerp(St->BackRot.Quaternion(), InOutPOV.Rotation.Quaternion(), K).Rotator();
		}
		St->LastViewRot = InOutPOV.Rotation;
	}
	return false;
}

void AOtlivPlayerController::BeginPlay()
{
	Super::BeginPlay();
	bShowMouseCursor = false;
	SetInputMode(FInputModeGameOnly());
	if (PlayerCameraManager)
	{
		PlayerCameraManager->AddNewCameraModifier(UOtlivLookModifier::StaticClass());
	}
}

AOtlivGameMode::AOtlivGameMode()
{
	PlayerControllerClass = AOtlivPlayerController::StaticClass();
	DefaultPawnClass = AOtlivPawn::StaticClass();
}

void AOtlivGameMode::StartPlay()
{
	GetWorld()->SpawnActor<AOtlivStory>();
	Super::StartPlay();
}
