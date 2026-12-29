using UnrealBuildTool;

public class JinMingChiEditorTarget : TargetRules
{
	public JinMingChiEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("JinMingChi");
	}
}
