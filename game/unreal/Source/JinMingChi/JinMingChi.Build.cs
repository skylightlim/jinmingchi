using System.IO;
using UnrealBuildTool;

public class JinMingChi : ModuleRules
{
	public JinMingChi(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "InputCore", "AudioMixer", "AudioCaptureCore" });
		PrivateDependencyModuleNames.AddRange(new[] { "Slate", "SlateCore", "WebSockets", "RenderCore", "RHI", "ImageCore" });
		if (Target.bBuildEditor) PrivateDependencyModuleNames.Add("MovieSceneCapture");      // 录像看动起来的样子（JmcShoot 的 film），只有开发版有
		// Core/：和引擎无关的游戏本体（Tests/ 里用 CMake 单独编、单独测）；Unreal/：接到引擎上的薄薄一层
		PrivateIncludePaths.AddRange(new[] { Path.Combine(ModuleDirectory, "Core"), Path.Combine(ModuleDirectory, "Unreal") });
		// 小数照标准算：测试（Tests/）就是这么编的。默认的「快算」会把 isfinite 这类检查优化掉，手机发来的坏数字就拦不住了
		FPSemantics = FPSemanticsMode.Precise;
		// 微软的编译器会误报这两样（优化以后才「到不了」的代码、和系统头文件里的函数撞名），Unreal 又当错误处理。在 Windows 上只警告；Linux 上照样当错误，真有问题逃不掉
		if (Target.Platform == UnrealTargetPlatform.Win64)
		{
			CppCompileWarningSettings.UnreachableCodeWarningLevel = WarningLevel.Warning;
			CppCompileWarningSettings.ShadowVariableWarningLevel = WarningLevel.Warning;
		}
		// 场地数据、字体、声音是散文件，程序直接读（Tools/venue.mjs、Tools/data.mjs 生成）
		RuntimeDependencies.Add("$(ProjectDir)/Content/Data/...", StagedFileType.NonUFS);
	}
}
