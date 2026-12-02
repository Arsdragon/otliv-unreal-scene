using UnrealBuildTool;

public class Scenes : ModuleRules
{
	public Scenes(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "MovieScene", "LevelSequence", "RHI", "Slate", "SlateCore", "EngineSettings", "CableComponent" });
	}
}
