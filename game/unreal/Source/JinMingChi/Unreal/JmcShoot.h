// 拍照走一圈：按单子一个机位一个机位停下来，等着色器编完、画面稳了，存一张图、记下这个镜头跑多快，拍完自己退出。
// 没有窗口也能拍（加 -RenderOffscreen）；在展位的电脑上用它量每个镜头的帧率。
//   -jmcshoot=market,palace,go,4,drum:0,crew:1,free,12/3/9/0/1/0/40    一项一项用逗号隔开：
//       机位名（JmcDrone.cpp 里那些）[:哪条船] · go 开一场机器人赛 · end 等到有船夺标（结果那 9 秒的开头，最多等 300 秒） · near[:哪条船] 等开了赛，让这条船马上到终点（near:-1 = 打平）：不用等一整场就能拍结果，后面接 end · 机位后面写 :won 就是赢的那条船 · ui 从这张起换成拍 / 不拍画面上的字 · 数字 = 干等几秒 · free 交还给导演 · 六七个数用 / 隔开 = 固定机位 位置/看哪儿[/竖直视角[/1 = 跟着船 1 走]] · !变量=数 改一个引擎变量，后面的照片都按它（!jmc.Moon=0.6） · key:Equals 按一下键盘上这个键（EKeys 的名字，走玩家按键的那条路；亮度键照样会记进这台机器的设置）
//       film 开始录像，再写一个 film 停：中间的机位只停不拍，画面一帧帧原样（BGRA，每秒 30 帧）写进 -jmcfilm=<文件或管道>，那头接 ffmpeg（只有开发版有）
//   -jmcsettle=2.5 每个机位停几秒   -jmcout=目录（默认 Saved/Shots）   -jmcui 连画面上的字一起拍
#pragma once
#include "CoreMinimal.h"

namespace jmc { class App; }
struct FJmcFilm;

class FJmcShoot {
public:
	void Start(const TCHAR* Cmd);
	bool Active() const { return !Stops.IsEmpty(); }
	bool Ui() const { return bUi || !Active(); }                // 画面上的字要不要（录像也听它的：不写 ui 就是干净的画面）
	static TSet<FString>& Missing();                            // 场景里要、可是还没导进来的模型：写在报告最后
	void Tick(jmc::App& App, double Now, double Dt);            // 每帧末尾调一次；没给 -jmcshoot 就什么也不做

private:
	struct FStop { FString Name, Set, Key; int32 Team = 0; double Wait = 0; TArray<double> Cam; };
	void Begin(jmc::App& App, double Now);
	void Finish();
	TArray<FStop> Stops;
	FString Out, Report;
	double Settle = 2.5, Since = 0, Sum = 0, Worst = 0, Gpu = 0, Game = 0, Draw = 0;
	int32 At = -1, Frames = 0, Shots = 0, Rest = 0;
	double Over = 0;            // MB that did not fit into the graphics card
	double Started = 0, Last = 0, Calm = 0; FString Stalls; int32 Stuck = 0;      // 整趟里卡过 0.1 秒以上的地方（刚拍完照的一秒不算）
	bool bUi = false, bDone = false;
	TSharedPtr<FJmcFilm> Film;
};
