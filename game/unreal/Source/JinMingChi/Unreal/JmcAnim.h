// 核心给每个人算好了「哪几段动作、各放到第几秒、各占多少」，这里照着混出姿势：不要动画蓝图。
#pragma once
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Components/SkinnedMeshComponent.h"
#include "JmcMood.h"
#include "JmcSpring.h"
#include "JmcAnim.generated.h"

class UAnimSequence;
class USkeletalMesh;

USTRUCT()
struct FJmcLayer {
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<UAnimSequence> Clip = nullptr;
	float Time = 0, Weight = 0;
};

// 几段动作混完再掰一下的骨头：鼓手的手腕和鼓槌、螺旋桨、马达
struct FJmcTwist {
	FName Bone, Pivot;                      // Pivot 有名字：在模型坐标里绕那根骨头的位置转；没有：在自己的坐标里转
	FQuat Turn = FQuat::Identity;
	FVector Shift = FVector::ZeroVector;    // 再挪一点（模型坐标，厘米）
};

struct FJmcRibbon { FName Up, Down; bool bBand = false, bSet = false; jmc::Spring A, B; };   // 飘带、腰带垂头：两节弹簧骨

struct FJmcAnimProxy : public FAnimInstanceProxy {
	FJmcAnimProxy() = default;
	explicit FJmcAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}
	virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override;
	virtual bool Evaluate(FPoseContext& Output) override;
	TArray<FJmcLayer, TInlineAllocator<8>> Layers;
	TArray<FJmcTwist, TInlineAllocator<9>> Twists;
	float Turn = 0, Aim = 0;
	bool bRibbons = false;

private:
	void Swing(FCompactPose& P);
	TArray<float> Share;                    // 每根骨头转几成
	TArray<FJmcRibbon> Ribbons;
};

UCLASS(Transient)
class UJmcAnim : public UAnimInstance {
	GENERATED_BODY()
public:
	UPROPERTY() TArray<FJmcLayer> Layers;
	TArray<FJmcTwist, TInlineAllocator<9>> Twists;      // 身架五节骨头，鼓手再加两只手、两根槌
	float Turn = 0, Aim = 0;                // 看客跟着船转身（弧度，绕脚下的竖线，越往上转得越多）；举着相机的，头和手转得一样多
	bool bRibbons = false;                  // 船上的人：抹额后面的飘带、腰带前面的垂头要甩

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FJmcAnimProxy(this); }
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override { delete Proxy; }
};

// A living face: the head keeps to the body's bones, Core/JmcMood says what the face does, Epic's own facial rig (the face mesh's post-process blueprint) turns the controls into skin and wrinkles
struct FJmcFaceProxy : public FAnimInstanceProxy {
	FJmcFaceProxy() = default;
	explicit FJmcFaceProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}
	virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override;
	virtual bool Evaluate(FPoseContext& Output) override;

private:
	TArray<FTransform> From;                // the body's bones, this frame
	TMap<FName, int32> Names; const void* Whose = nullptr;
	TArray<int32> Same;                     // for each bone here the same one of the body
	jmc::Mood Mood;
};
UCLASS(Transient)
class UJmcFace : public UAnimInstance {
	GENERATED_BODY()
public:
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Body = nullptr;
	jmc::Mood Mood;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FJmcFaceProxy(this); }
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override { delete Proxy; }
};

// 岸上几百人：姿势在 AJmcScreen::UpdateCrowd 里一批算完，直接写进网格，不走引擎的动画系统（那一套每人要排队、开任务、收尾，几百人就是好几毫秒）。
struct FJmcWant {                           // 一个人这一刻要摆的姿势
	TArray<FJmcLayer, TInlineAllocator<2>> Layers;
	TArray<FJmcTwist, TInlineAllocator<9>> Twists;
	float Turn = 0, Aim = 0;
};
struct FJmcRig {                            // 一个网格的骨架，用这个网格的人共用
	explicit FJmcRig(const FBoneContainer& Bones);
	static FBoneContainer Bones(const USkeletalMesh& Mesh);           // 全部骨头
	void Pose(const FJmcWant& Want, TArray<FTransform>& Out) const;   // Out：每根骨头在模型坐标里的位置。好几个线程可以同时算

private:
	FBoneContainer Box;
	TArray<float> Share;                    // 每根骨头转几成
};

// 还是普通的骨骼网格（光追的影子、倒影都照样对），只是自己不 Tick，姿势由别人写。手里的东西也用它，骨头跟着人走
UCLASS(Transient)
class UJmcPerson : public USkinnedMeshComponent {
	GENERATED_BODY()
public:
	UJmcPerson();
	void Show();                            // 骨头都写进 GetEditableComponentSpaceTransforms() 了：交给渲染
	virtual void RefreshBoneTransforms(FActorComponentTickFunction* TickFunction = nullptr) override {}

protected:
	virtual bool AllocateTransformData() override;
};
