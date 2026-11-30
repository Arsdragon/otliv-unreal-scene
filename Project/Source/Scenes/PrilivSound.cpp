// The sound of scene 2 by the story clock. Everything is inside the suit: loops whose level follows the clock, one-shots
// at their story seconds, lines of the suit that never overlap, breath and heart by their rates.
// The table is Content/Scene2/Data/priliv_audio.txt, written by Scripts/scene2/s2_audio.py from Audio/scene2/layers/layers.json;
// the sounds are /Game/Scene2/Audio/L/<name>. Every gain is the number to multiply the file by (the mix is inside).
// At the cut (the white flash of the last fragment) every sound stops at once.
#include "PrilivStory.h"
#include "Components/AudioComponent.h"
#include "Sound/SoundBase.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

float APrilivStory::SndGrid(const TArray<float>& A, double Sec) const
{
	if (A.Num() < 2) { return A.Num() ? A[0] : 0.f; }
	const double F = FMath::Clamp((Sec - SndFrom) / FMath::Max(SndStep, 0.001f), 0.0, double(A.Num() - 1));
	const int32 I = FMath::Min(int32(F), A.Num() - 2);
	return FMath::Lerp(A[I], A[I + 1], float(F - I));
}

USoundBase* APrilivStory::Sound(const FString& Name)
{
	const FName Key(*Name);
	if (const TObjectPtr<USoundBase>* P = Snd.Find(Key)) { return P->Get(); }
	USoundBase* W = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Scene2/Audio/L/%s.%s"), *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
	Snd.Add(Key, W);
	if (!W) { ++SndMissing; }
	return W;
}

void APrilivStory::InitSound()
{
	TArray<FString> Lines;
	if (!FFileHelper::LoadFileToStringArray(Lines, *FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Scene2"), TEXT("Data"), TEXT("priliv_audio.txt"))))
	{
		Log(TEXT("sound: no table (Content/Scene2/Data/priliv_audio.txt), the scene is silent"));
		return;
	}
	auto Floats = [](const TArray<FString>& W, int32 From, TArray<float>& Out)
	{
		Out.Reset(W.Num());
		for (int32 i = From; i < W.Num(); ++i) { Out.Add(FCString::Atof(*W[i])); }
	};
	for (const FString& L : Lines)
	{
		TArray<FString> W;
		L.ParseIntoArrayWS(W);
		if (W.Num() < 2) { continue; }
		if (W[0] == TEXT("G") && W.Num() >= 5) { SndFrom = FCString::Atof(*W[1]); SndStep = FCString::Atof(*W[2]); SndDuck = FCString::Atof(*W[3]); SndCut = FCString::Atof(*W[4]); }
		else if (W[0] == TEXT("L") && W.Num() >= 5) { FSndLoop& X = SndLoops.AddDefaulted_GetRef(); X.Name = W[1]; X.Seconds = FCString::Atof(*W[2]); Floats(W, 3, X.Gain); }
		else if (W[0] == TEXT("E") && W.Num() >= 4) { SndEvents.Add({ FCString::Atof(*W[1]), W[2], FCString::Atof(*W[3]), 0.f }); }
		else if (W[0] == TEXT("V") && W.Num() >= 5) { SndLines.Add({ FCString::Atof(*W[1]), W[2], FCString::Atof(*W[3]), FCString::Atof(*W[4]) }); }
		else if (W[0] == TEXT("B") && W.Num() >= 3) { BreathMid = FCString::Atof(*W[1]); BreathHeavy = FCString::Atof(*W[2]); }
		else if (W[0] == TEXT("BR")) { Floats(W, 1, BreathRate); }
		else if (W[0] == TEXT("BG")) { Floats(W, 1, BreathGain); }
		else if (W[0] == TEXT("HB")) { Floats(W, 1, HeartBpm); }
		else if (W[0] == TEXT("HG")) { Floats(W, 1, HeartGain); }
	}
	for (const FSndLoop& X : SndLoops)
	{
		USoundBase* W = Sound(X.Name);
		LoopAC.Add(W ? UGameplayStatics::CreateSound2D(this, W, 1.f, 1.f, 0.f, nullptr, false, false) : nullptr);
	}
	for (const FSndShot& E : SndEvents) { Sound(E.Name); }
	for (const FSndShot& E : SndLines) { Sound(E.Name); }
	for (const TCHAR* K : { TEXT("calm"), TEXT("mid"), TEXT("heavy") }) { for (int32 V = 0; V < 4; ++V) { Sound(FString::Printf(TEXT("breath_%s_%d"), K, V)); } }
	for (int32 V = 0; V < 3; ++V) { Sound(FString::Printf(TEXT("heart_%d"), V)); }
	// a test start in the middle: what is already behind is not played
	while (NextEvent < SndEvents.Num() && SndEvents[NextEvent].S < S - 0.5) { ++NextEvent; }
	while (NextLine < SndLines.Num() && SndLines[NextLine].S < S - 0.5) { ++NextLine; }
	BreathNext = FMath::Max(S, 0.0) + 0.5;
	bSound = true;
	Log(FString::Printf(TEXT("sound: %d loops, %d events, %d lines, %d sounds missing"), SndLoops.Num(), SndEvents.Num(), SndLines.Num(), SndMissing));
}

void APrilivStory::Shot(const FString& Name, float Gain)
{
	if (Gain < 0.0003f) { return; }
	if (USoundBase* W = Sound(Name))
	{
		if (UAudioComponent* C = UGameplayStatics::SpawnSound2D(this, W, Gain)) { LiveShots.Add(C); }
	}
}

void APrilivStory::TickSound(float RealDt)
{
	if (!bSound || bSndCut) { return; }
	if (S >= SndCut)
	{
		// the white flash: silence at once and to the end
		bSndCut = true;
		for (UAudioComponent* C : LoopAC) { if (C && C->IsPlaying()) { C->Stop(); } }
		for (const TWeakObjectPtr<UAudioComponent>& C : LiveShots) { if (C.IsValid()) { C->Stop(); } }
		LiveShots.Reset();
		Log(TEXT("sound: cut"));
		return;
	}
	if (S < 0.0) { return; }
	VoiceLeft -= RealDt;
	const bool bTalk = VoiceLeft > 0.f;
	DuckNow = FMath::FInterpTo(DuckNow, bTalk ? SndDuck : 1.f, RealDt, bTalk ? 12.f : 2.5f);

	for (int32 i = 0; i < SndLoops.Num(); ++i)
	{
		UAudioComponent* C = LoopAC.IsValidIndex(i) ? LoopAC[i].Get() : nullptr;
		if (!C) { continue; }
		const float V = SndGrid(SndLoops[i].Gain, S) * DuckNow;
		if (V > 0.0002f)
		{
			// every loop keeps its own place on the story clock: the music is the same on every run
			if (!C->IsPlaying()) { C->Play(SndLoops[i].Seconds > 0.f ? float(FMath::Fmod(S, double(SndLoops[i].Seconds))) : 0.f); }
			C->SetVolumeMultiplier(V);
		}
		else if (C->IsPlaying()) { C->Stop(); }
	}

	while (NextEvent < SndEvents.Num() && SndEvents[NextEvent].S <= S)
	{
		Shot(SndEvents[NextEvent].Name, SndEvents[NextEvent].Gain * DuckNow);
		++NextEvent;
	}
	// a line starts when the clock passes its second; never over another line
	if (NextLine < SndLines.Num() && SndLines[NextLine].S <= S && VoiceLeft < -0.3f)
	{
		const FSndShot& L = SndLines[NextLine];
		Shot(L.Name, L.Gain);
		VoiceLeft = L.Seconds;
		Log(FString::Printf(TEXT("voice: %s"), *L.Name));
		++NextLine;
	}
	if (S >= BreathNext)
	{
		const float Rate = FMath::Max(SndGrid(BreathRate, S), 4.f);
		const TCHAR* Kind = Rate >= BreathHeavy ? TEXT("heavy") : (Rate >= BreathMid ? TEXT("mid") : TEXT("calm"));
		Shot(FString::Printf(TEXT("breath_%s_%d"), Kind, FMath::RandRange(0, 3)), SndGrid(BreathGain, S) * DuckNow);
		BreathNext = FMath::Max(BreathNext, S - 1.0) + 60.0 / Rate;
	}
	const float HG = SndGrid(HeartGain, S);
	if (HG <= 0.f) { HeartNext = S; }
	else if (S >= HeartNext)
	{
		Shot(FString::Printf(TEXT("heart_%d"), FMath::RandRange(0, 2)), HG * DuckNow);
		HeartNext = S + 60.0 / FMath::Max(SndGrid(HeartBpm, S), 30.f);
	}
	if (LiveShots.Num() > 48) { LiveShots.RemoveAll([](const TWeakObjectPtr<UAudioComponent>& C) { return !C.IsValid() || !C->IsPlaying(); }); }
}
