// The sound of scene 1 by the story clock (v1.3). Before and after the walk the old fixed mix (mix_v3) plays, started
// at the story second and kept there. During the walk the clock is elastic, so the sound is made of layers
// (OtlivAudioData.h, generated from Audio/scene1/layers/layers.json): loops whose level follows the clock, one-shots
// triggered by the player's steps, by timers and by the clock, lines of the board that never overlap.
#include "OtlivWalk.h"
#include "OtlivRouteData.h"
#include "OtlivAudioData.h"
#include "Components/AudioComponent.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"
#include "Kismet/GameplayStatics.h"
#include "AudioDevice.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"

namespace
{
	// a level by the story clock: the table has one value per story second
	float Grid(const float* A, double Sec)
	{
		const double F = FMath::Clamp((FMath::Min(Sec, double(OtlivAudio::Hold)) - OtlivAudio::GridFrom) / OtlivAudio::GridStep, 0.0, double(OtlivAudio::GridNum - 1));
		const int32 I = FMath::Min(int32(F), OtlivAudio::GridNum - 2);
		return FMath::Lerp(A[I], A[I + 1], float(F - I));
	}

	float Near(float D, float Ref, float Pow)
	{
		return FMath::Min(1.f, FMath::Pow(Ref / FMath::Max(D, 30.f), Pow));
	}
}

USoundBase* AOtlivStory::Sound(const TCHAR* Name) const
{
	const TObjectPtr<USoundBase>* P = Snd.Find(FName(Name));
	return P ? P->Get() : nullptr;
}

void AOtlivStory::InitSound()
{
	TArray<FString> Names;
	for (const OtlivAudio::FLoop& L : OtlivAudio::Loops) { Names.Add(L.Name); }
	for (const OtlivAudio::FEvent& E : OtlivAudio::Events) { Names.Add(E.Name); }
	for (const OtlivAudio::FLine& L : OtlivAudio::Lines) { Names.Add(L.Name); }
	for (const OtlivAudio::FNote& N : OtlivAudio::BellBright) { Names.AddUnique(N.Name); }
	for (const OtlivAudio::FNote& N : OtlivAudio::BellLow) { Names.AddUnique(N.Name); }
	Names.Append({ TEXT("hurry_out"), TEXT("hurry_back"), TEXT("drone_loop"), TEXT("drone_alarm"), TEXT("beacon_pip"), TEXT("pulse_D2"), TEXT("pulse_D1") });
	for (const TCHAR* C : { TEXT("calm"), TEXT("mid"), TEXT("heavy") }) { for (int32 V = 0; V < 3; ++V) { Names.Add(FString::Printf(TEXT("breath_%s_%d"), C, V)); } }
	for (int32 D : { 45, 25, 10 }) { for (const TCHAR* R : { TEXT("walk"), TEXT("run") }) { for (int32 V = 0; V < 4; ++V) { Names.Add(FString::Printf(TEXT("step_w%d_%s_%d"), D, R, V)); } } }
	for (int32 V = 0; V < 4; ++V) { Names.Add(FString::Printf(TEXT("step_metal_%d"), V)); }
	int32 Missing = 0;
	for (const FString& N : Names)
	{
		USoundBase* W = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Scene1/Audio/L/%s.%s"), *N, *N), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (W) { Snd.Add(FName(*N), W); } else { ++Missing; }
	}
	MixSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Scene1/Audio/mix_v3.mix_v3"), nullptr, LOAD_NoWarn | LOAD_Quiet);

	// a sound placed in the world is only panned by its direction: the distance is counted here, by the rules of the mix
	PanOnly = NewObject<USoundAttenuation>(this);
	PanOnly->Attenuation.bAttenuate = false;
	PanOnly->Attenuation.bSpatialize = true;
	PanOnly->Attenuation.bAttenuateWithLPF = false;

	for (const OtlivAudio::FLoop& L : OtlivAudio::Loops)
	{
		UAudioComponent* C = Sound(L.Name) ? UGameplayStatics::CreateSound2D(this, Sound(L.Name), 1.f, 1.f, 0.f, nullptr, false, false) : nullptr;
		LoopAC.Add(C);
	}
	if (MixSound) { MixAC = UGameplayStatics::CreateSound2D(this, MixSound, 1.f, 1.f, 0.f, nullptr, false, false); }
	if (USoundBase* D = Sound(TEXT("drone_loop")))
	{
		DroneAC = NewObject<UAudioComponent>(this);
		DroneAC->SetupAttachment(RootComponent);
		DroneAC->SetSound(D);
		DroneAC->bAutoActivate = false; DroneAC->bAutoDestroy = false;
		DroneAC->bAllowSpatialization = true; DroneAC->bOverrideAttenuation = true;
		DroneAC->AttenuationOverrides = PanOnly->Attenuation;
		DroneAC->RegisterComponent();
	}
	const FAudioDevice* AD = GetWorld()->GetAudioDeviceRaw();
	Log(FString::Printf(TEXT("sound: %d layer sounds loaded, %d missing, fixed mix %s, voices at once: %d"), Snd.Num(), Missing, MixSound ? TEXT("found") : TEXT("missing"),
		AD ? AD->GetMaxChannels() : 0), true);
}

void AOtlivStory::Shot2D(const TCHAR* Name, float Gain)
{
	if (Gain < 0.0003f) { return; }
	if (USoundBase* W = Sound(Name)) { UGameplayStatics::PlaySound2D(this, W, Gain); }
}

void AOtlivStory::ShotAt(const TCHAR* Name, const FVector& Where, float Gain)
{
	if (Gain < 0.0003f) { return; }
	if (USoundBase* W = Sound(Name)) { UGameplayStatics::PlaySoundAtLocation(this, W, Where, FRotator::ZeroRotator, Gain, 1.f, 0.f, PanOnly); }
}

bool AOtlivStory::Say(const TCHAR* Name, float Gain, float Seconds)
{
	if (VoiceLeft > -0.4f) { return false; }                      // a line is sounding, or has only just ended
	if (USoundBase* W = Sound(Name)) { UGameplayStatics::PlaySound2D(this, W, Gain); }
	VoiceLeft = Seconds;
	Log(FString::Printf(TEXT("voice: %s"), Name), true);
	return true;
}

void AOtlivStory::StepSound(bool bRun, bool bMetal)
{
	const float Bed = WalkFade * DuckNow;
	const int32 V = FMath::RandRange(0, 3);
	if (bMetal)
	{
		Shot2D(*FString::Printf(TEXT("step_metal_%d"), V), OtlivAudio::StepMetal * OtlivAudio::StepMetalK[V] * Bed);
		return;
	}
	// the water gets shallower as it runs away to the wave: 45 cm, 25 cm from about 4:55, 10 cm from about 5:40
	const float Depth = S < 280.0 ? 45.f : S < 310.0 ? FMath::Lerp(45.f, 25.f, float(S - 280.0) / 30.f) : S < 370.0 ? FMath::Lerp(25.f, 10.f, float(S - 310.0) / 60.f) : 10.f;
	const int32 Di = Depth > 35.f ? 0 : Depth > 17.5f ? 1 : 2;
	static const int32 Cm[3] = { 45, 25, 10 };
	const float G = (bRun ? OtlivAudio::StepRun : OtlivAudio::StepWalk) * FMath::FRandRange(0.75f, 1.25f) * OtlivAudio::StepK[Di][bRun ? 1 : 0][V] * Bed;
	Shot2D(*FString::Printf(TEXT("step_w%d_%s_%d"), Cm[Di], bRun ? TEXT("run") : TEXT("walk"), V), G);
}

void AOtlivStory::TickSound(float Dt)
{
	const bool bWalk = IsWalking();
	const bool bJump = FMath::Abs((S - PrevS) - double(Dt) * Rate) > 0.35;        // a hitch or a test jump: the clock moved, the sound did not

	// ---- the fixed mix: from the story second, before the walk and after it; 1.5 s to hand over
	const bool bMixWanted = !bWalk && S >= 0.0 && S < 549.5;
	if (bMixWanted && Phase == EOtlivPhase::Story0) { MixVol = 1.f; }      // the film simply starts; only the walk is faded into and out of
	else { MixVol = FMath::FInterpConstantTo(MixVol, bMixWanted ? 1.f : 0.f, Dt, 1.f / 1.5f); }
	if (MixAC)
	{
		if (MixVol > 0.f || bMixWanted)
		{
			if (!MixAC->IsPlaying() || (bJump && bMixWanted)) { MixAC->Play(float(FMath::Max(S, 0.0))); }
			MixAC->SetVolumeMultiplier(FMath::Max(MixVol, 0.001f));
		}
		else if (MixAC->IsPlaying()) { MixAC->Stop(); }
	}

	// ---- the layers of the walk
	WalkFade = FMath::FInterpConstantTo(WalkFade, bWalk ? 1.f : 0.f, Dt, 1.f / 1.5f);
	VoiceLeft -= Dt;
	const bool bTalk = VoiceLeft > 0.f;
	if (bTalk) { SinceLine = 0.f; }                               // the pause before a "hurry" phrase is counted from the end of any line
	DuckNow = FMath::FInterpTo(DuckNow, bTalk ? OtlivAudio::Duck : 1.f, Dt, bTalk ? 12.f : 2.5f);
	const float Bed = WalkFade * DuckNow;

	for (int32 i = 0; i < OtlivAudio::LoopNum; ++i)
	{
		UAudioComponent* C = LoopAC.IsValidIndex(i) ? LoopAC[i].Get() : nullptr;
		if (!C) { continue; }
		const float V = Grid(OtlivAudio::Loops[i].Gain, S) * Bed;
		if (V > 0.0002f)
		{
			if (!C->IsPlaying()) { C->Play(FMath::FRandRange(0.f, 20.f)); }
			C->SetVolumeMultiplier(V);
		}
		else if (C->IsPlaying()) { C->Stop(); }
	}

	FVector Ear = FVector::ZeroVector;
	if (const APlayerController* PC = GetWorld()->GetFirstPlayerController()) { if (PC->PlayerCameraManager) { Ear = PC->PlayerCameraManager->GetCameraLocation(); } }
	const FVector DronePos(Col(S, 8), Col(S, 9), Col(S, 10));
	const float DroneDist = FVector::Dist(Ear, DronePos);
	if (DroneAC)
	{
		const float V = (bWalk || WalkFade > 0.f) && S < 397.0 ? OtlivAudio::DroneGain * FMath::Min(1.f, OtlivAudio::DroneRef / FMath::Max(DroneDist, 80.f)) * Bed : 0.f;
		DroneAC->SetWorldLocation(DronePos);
		if (V > 0.0002f)
		{
			if (!DroneAC->IsPlaying()) { DroneAC->Play(); }
			DroneAC->SetVolumeMultiplier(V);
		}
		else if (DroneAC->IsPlaying()) { DroneAC->Stop(); }
	}
	if (NicheAC)                                                   // the long piece at the niche: its level follows the distance
	{
		if (NicheAC->IsPlaying()) { NicheAC->SetVolumeMultiplier(FMath::Max(NicheGain * Near(FVector::Dist(Ear, NichePos), NicheRef, 1.f) * Bed, 0.0005f)); }
		else { NicheAC = nullptr; }
	}

	if (bWalk && !bJump)
	{
		// events by the clock
		for (const OtlivAudio::FEvent& E : OtlivAudio::Events)
		{
			if (!(PrevS < E.S && S >= E.S)) { continue; }
			if (E.At == 0) { Shot2D(E.Name, E.Gain * Bed); }
			else if (E.At == 1) { ShotAt(E.Name, DronePos, E.Gain * Near(DroneDist, E.Ref, E.Pow) * Bed); }
			else if (E.Seconds > 5.f)
			{
				if (USoundBase* W = Sound(E.Name))
				{
					NichePos = FVector(E.X, E.Y, E.Z); NicheGain = E.Gain; NicheRef = E.Ref;
					NicheAC = UGameplayStatics::SpawnSoundAtLocation(this, W, NichePos, FRotator::ZeroRotator, FMath::Max(E.Gain * Near(FVector::Dist(Ear, NichePos), E.Ref, 1.f) * Bed, 0.0005f), 1.f, 0.f, PanOnly);
				}
			}
			else { const FVector P(E.X, E.Y, E.Z); ShotAt(E.Name, P, E.Gain * Near(FVector::Dist(Ear, P), E.Ref, E.Pow) * Bed); }
			Log(FString::Printf(TEXT("sound: %s"), E.Name), true);
		}
		// the beacon of the wreck: with every blink (the blink follows the clock)
		if (S >= OtlivAudio::BeaconFrom && S <= OtlivAudio::Hold && FMath::FloorToInt32(S / OtlivAudio::BeaconEvery) != FMath::FloorToInt32(PrevS / OtlivAudio::BeaconEvery))
		{
			const FVector P(OtlivAudio::BeaconX, OtlivAudio::BeaconY, OtlivAudio::BeaconZ);
			ShotAt(TEXT("beacon_pip"), P, OtlivAudio::BeaconGain * Near(FVector::Dist(Ear, P), OtlivAudio::BeaconRef, OtlivAudio::BeaconPow) * Bed);
		}
		// the drone hurries on the way back
		if (S >= OtlivAudio::AlarmFrom && S < 392.0)
		{
			AlarmIn -= Dt;
			if (AlarmIn <= 0.f) { AlarmIn = OtlivAudio::AlarmEvery; ShotAt(TEXT("drone_alarm"), DronePos, OtlivAudio::AlarmGain * Near(DroneDist, OtlivAudio::AlarmRef, OtlivAudio::AlarmPow) * Bed); }
		}
		// music: rare glass notes; the pulse of the flight back in the tempo of the moment
		if (S < OtlivAudio::BellUntil)
		{
			BellIn -= Dt;
			if (BellIn <= 0.f)
			{
				const bool bBright = S < OtlivAudio::BellBrightUntil;
				if (bBright)
				{
					const OtlivAudio::FNote& N = OtlivAudio::BellBright[FMath::RandRange(0, 7)];
					Shot2D(N.Name, FMath::FRandRange(OtlivAudio::BellBrightGain[0], OtlivAudio::BellBrightGain[1]) * N.K * Bed);
					if (FMath::FRand() < OtlivAudio::BellSecondChance) { Bell2In = FMath::FRandRange(OtlivAudio::BellSecondAfter[0], OtlivAudio::BellSecondAfter[1]); }
					BellIn = FMath::FRandRange(OtlivAudio::BellBrightEvery[0], OtlivAudio::BellBrightEvery[1]);
				}
				else
				{
					const OtlivAudio::FNote& N = OtlivAudio::BellLow[FMath::RandRange(0, 4)];
					Shot2D(N.Name, FMath::FRandRange(OtlivAudio::BellLowGain[0], OtlivAudio::BellLowGain[1]) * N.K * Bed);
					BellIn = FMath::FRandRange(OtlivAudio::BellLowEvery[0], OtlivAudio::BellLowEvery[1]);
				}
			}
			if (Bell2In > 0.f)
			{
				Bell2In -= Dt;
				if (Bell2In <= 0.f) { const OtlivAudio::FNote& N = OtlivAudio::BellBright[FMath::RandRange(OtlivAudio::BellSecondFrom, 7)]; Shot2D(N.Name, OtlivAudio::BellSecondGain * N.K * Bed); }
			}
		}
		const float PulseG = Grid(OtlivAudio::PulseGain, S) * Bed;
		if (PulseG > 0.f)
		{
			Beat += double(Grid(OtlivAudio::PulseBpm, S)) / 60.0 * Dt;
			const int32 K = int32(Beat);
			if (K != BeatNo)
			{
				BeatNo = K;
				if (K % 8 != 7) { const bool bLow = K % 16 == 15; Shot2D(bLow ? TEXT("pulse_D1") : TEXT("pulse_D2"), PulseG * (K % 4 == 0 ? 1.f : 0.62f) * OtlivAudio::PulseK[bLow ? 1 : 0]); }
			}
		}
		// breathing: calm on the walk, heavy on the run
		BreathIn -= Dt;
		if (BreathIn <= 0.f)
		{
			const float PerMin = FMath::Max(Grid(OtlivAudio::BreathPerMin, S), 6.f);
			const int32 Cls = PerMin <= 20.f ? 0 : PerMin <= 36.f ? 1 : 2;
			static const TCHAR* ClsName[3] = { TEXT("calm"), TEXT("mid"), TEXT("heavy") };
			const int32 V = FMath::RandRange(0, 2);
			Shot2D(*FString::Printf(TEXT("breath_%s_%d"), ClsName[Cls], V), Grid(OtlivAudio::BreathGain, S) * OtlivAudio::BreathK[Cls][V] * Bed);
			BreathIn = 60.f / PerMin * FMath::FRandRange(0.94f, 1.06f);
		}
		// the lines of the board: when the clock passes their time, one after another
		if (NextLine < OtlivAudio::LineNum && S >= OtlivAudio::Lines[NextLine].S)
		{
			const OtlivAudio::FLine& L = OtlivAudio::Lines[NextLine];
			if (Say(L.Name, L.Gain, L.Seconds)) { ++NextLine; }
		}
	}
	PrevS = S;
}

void AOtlivStory::SoundBeginWalk()
{
	// lines whose time passed before the walk began (a test start in the middle) are not said late
	NextLine = 0;
	while (NextLine < OtlivAudio::LineNum && OtlivAudio::Lines[NextLine].S < S - 0.5) { ++NextLine; }
	BellIn = FMath::FRandRange(2.f, 6.f); Bell2In = 0.f; BreathIn = 1.f; AlarmIn = 0.f; Beat = 0.0; BeatNo = -1;
}

void AOtlivStory::SayHurry(bool bBack)
{
	const OtlivAudio::FLine& L = bBack ? OtlivAudio::HurryBack : OtlivAudio::HurryOut;
	Say(L.Name, L.Gain, L.Seconds);
}
