using UnrealBuildTool;

public class JinMingChiTarget : TargetRules
{
	public JinMingChiTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("JinMingChi");
	}
}
