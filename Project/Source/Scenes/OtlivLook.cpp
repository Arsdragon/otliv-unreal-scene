#include "OtlivLook.h"
#include "OtlivWalk.h"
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
	Yaw = TargetYaw;
	Pitch = TargetPitch;
}

bool UOtlivLookModifier::ModifyCamera(float DeltaTime, FMinimalViewInfo& InOutPOV)
{
	if (!Story.IsValid()) { Story = AOtlivStory::Get(CameraOwner); }
	AOtlivStory* St = Story.Get();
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
	if (const APlayerController* PC = CameraOwner ? CameraOwner->GetOwningPlayerController() : nullptr)
	{
		float DX = 0.f, DY = 0.f;
		PC->GetInputMouseDelta(DX, DY);
		TargetYaw = FMath::Clamp(TargetYaw + DX * DegreesPerCount, -YawLimit, YawLimit);
		TargetPitch = FMath::Clamp(TargetPitch + DY * DegreesPerCount, -PitchDown, PitchUp);
	}
	Yaw = FMath::FInterpTo(Yaw, TargetYaw, DeltaTime, Smoothing);
	Pitch = FMath::FInterpTo(Pitch, TargetPitch, DeltaTime, Smoothing);
	// yaw around the world vertical, pitch around the turned right axis; the mouse adds no roll. Turning in the camera's
	// own frame (as before) tilted the horizon whenever the story camera was pitched or rolled. The camera's own roll
	// from the story (the shake when the wave hits) stays as it is.
	FRotator R = InOutPOV.Rotation;
	R.Yaw = FRotator::NormalizeAxis(R.Yaw + Yaw);
	R.Pitch = FMath::Clamp(FRotator::NormalizeAxis(R.Pitch) + Pitch, -89.f, 89.f);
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
