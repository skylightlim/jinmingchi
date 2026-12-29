#include "JmcAnim.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "JmcConvert.h"
#include "JmcCrowd.h"

void FJmcAnimProxy::PreUpdate(UAnimInstance* Instance, float DeltaSeconds) {
	FAnimInstanceProxy::PreUpdate(Instance, DeltaSeconds);
	Layers.Reset();
	for (const FJmcLayer& L : CastChecked<UJmcAnim>(Instance)->Layers) if (L.Clip && L.Weight > 0.001f) Layers.Add(L);
	const UJmcAnim* A = CastChecked<UJmcAnim>(Instance); Twists = A->Twists; Turn = A->Turn; Aim = A->Aim; bRibbons = A->bRibbons;
}

static FCompactPoseBoneIndex BoneAt(const FCompactPose& P, FName Name) {
	const int32 I = Name.IsNone() ? INDEX_NONE : P.GetBoneContainer().GetPoseBoneIndexForBoneName(Name);
	return I == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : P.GetBoneContainer().MakeCompactPoseIndex(FMeshPoseBoneIndex(I));
}
static FTransform InModel(const FCompactPose& P, FCompactPoseBoneIndex I) {   // 骨头在模型坐标里的位置
	FTransform T = P[I];
	for (I = P.GetParentBoneIndex(I); I.GetInt() != INDEX_NONE; I = P.GetParentBoneIndex(I)) T *= P[I];
	return T;
}
static void Twist(FCompactPose& P, const FJmcTwist& T) {
	const FCompactPoseBoneIndex I = BoneAt(P, T.Bone); if (I.GetInt() == INDEX_NONE) return;
	const FCompactPoseBoneIndex Up = P.GetParentBoneIndex(I), At = BoneAt(P, T.Pivot);
	FTransform M = InModel(P, I);
	if (At.GetInt() == INDEX_NONE) M.SetRotation(M.GetRotation() * T.Turn);
	else { const FVector C = InModel(P, At).GetLocation(); M.SetLocation(C + T.Turn.RotateVector(M.GetLocation() - C)); M.SetRotation(T.Turn * M.GetRotation()); }
	M.AddToTranslation(T.Shift);
	P[I] = Up.GetInt() == INDEX_NONE ? M : M.GetRelativeTransform(InModel(P, Up));
	P[I].NormalizeRotation();
}

// Blender 里的骨头名带点（thigh.L），导入时可能被换成下划线
static FCompactPoseBoneIndex Named(const FCompactPose& P, const char* Name) { const FString N(UTF8_TO_TCHAR(Name)); const FCompactPoseBoneIndex I = BoneAt(P, FName(*N)); return I.GetInt() != INDEX_NONE ? I : BoneAt(P, FName(*N.Replace(TEXT("."), TEXT("_")))); }

// 看客转身：每根骨头绕模型原点的竖线多转自己那几成。父子转得一样多的不用动
static void Shares(const FBoneContainer& Box, TArray<float>& Share) {
	const int32 N = Box.GetCompactPoseNumBones(); if (Share.Num() == N) return;
	Share.SetNumUninitialized(N); for (int32 i = 0; i < N; i++) Share[i] = float(jmc::turnShare(TCHAR_TO_UTF8(*Box.GetReferenceSkeleton().GetBoneName(Box.MakeMeshPoseIndex(FCompactPoseBoneIndex(i)).GetInt()).ToString())));
}
static void TurnBody(FCompactPose& P, const TArray<float>& Share, float Turn, float Aim) {
	const int32 N = P.GetNumBones();
	const auto Part = [&](int32 I) { return FMath::Lerp(Share[I], FMath::Min(Share[I], 0.59f), Aim); };
	TArray<FTransform, TInlineAllocator<96>> G; G.SetNumUninitialized(N);   // 没转之前，每根骨头在模型坐标里的位置
	for (const FCompactPoseBoneIndex I : P.ForEachBoneIndex()) {
		const int32 Up = P.GetParentBoneIndex(I).GetInt(); G[I.GetInt()] = Up == INDEX_NONE ? P[I] : P[I] * G[Up];
		const float D = Part(I.GetInt()) - (Up == INDEX_NONE ? 0.f : Part(Up)); if (FMath::Abs(D) < 1e-4f) continue;
		const FTransform M = G[I.GetInt()] * FTransform(JmcUe::Yaw(double(Turn * D)));
		P[I] = Up == INDEX_NONE ? M : M.GetRelativeTransform(G[Up]); P[I].NormalizeRotation();
	}
}

// 飘带：在世界坐标里甩（船一窜一窜、人前俯后仰都带得动它）。左右镜像的桨手，把整个世界也照一面镜子再算，骨头就不用管镜像
void FJmcAnimProxy::Swing(FCompactPose& P) {
	using namespace JmcUe;
	if (Ribbons.IsEmpty()) for (const bool bBand : {true, false}) for (const TCHAR* K : {TEXT("0"), TEXT("1")}) { FJmcRibbon R; const FString N = FString(bBand ? TEXT("band") : TEXT("sash")) + K; R.Up = FName(*(N + TEXT("a"))); R.Down = FName(*(N + TEXT("b"))); R.bBand = bBand; Ribbons.Add(R); }
	FMatrix M = GetComponentTransform().ToMatrixWithScale(); if (M.Determinant() < 0) M = M * FScaleMatrix(FVector(1, -1, 1));
	const FTransform World(M); const double Dt = FMath::Min(double(GetDeltaSeconds()), 1.0 / 20);
	const auto Where = [&](FCompactPoseBoneIndex I) { const FTransform T = InModel(P, I) * World; return jmc::Place{FromUe(T.GetLocation()), Core(T.GetRotation()), T.GetScale3D().X}; };
	const auto Balls = [&](const auto& Knobs, jmc::Ball* Out) { int32 N = 0; for (const jmc::Knob& K : Knobs) { const FCompactPoseBoneIndex I = Named(P, K.bone); if (I.GetInt() == INDEX_NONE) continue; const jmc::Place H = Where(I); Out[N++] = {H.out({0, K.y, 0}), K.r}; } return N; };
	jmc::Ball Head[4], Lap[4]; const int32 NH = Balls(jmc::HEAD_KNOBS, Head), NL = Balls(jmc::LAP_KNOBS, Lap);
	for (FJmcRibbon& R : Ribbons) {
		const FCompactPoseBoneIndex A = BoneAt(P, R.Up), B = BoneAt(P, R.Down); if (A.GetInt() == INDEX_NONE || B.GetInt() == INDEX_NONE) continue;
		const FTransform &Ra = P.GetBoneContainer().GetRefPoseTransform(A), &Rb = P.GetBoneContainer().GetRefPoseTransform(B); const jmc::Place Root = Where(P.GetParentBoneIndex(A));
		if (!R.bSet) {                                                // 从静止的样子量一次：每节多长、挂在哪
			R.bSet = true; R.A.set = R.B.set = R.bBand ? jmc::BAND : jmc::SASH; R.A.at = FromUe(Ra.GetLocation()); R.A.rest = Core(Ra.GetRotation()); R.A.child = R.B.at = FromUe(Rb.GetLocation()); R.B.rest = Core(Rb.GetRotation()); R.B.child = R.B.at.norm() * (R.bBand ? 0.07 : 0.12);
			R.A.still(Root); R.B.still({Root.out(R.A.at), Root.rot * R.A.rest, Root.scale});
		}
		const jmc::Ball* Hit = R.bBand ? Head : Lap; const int32 N = R.bBand ? NH : NL;
		const jmc::Quat Qa = R.A.step(Root, Hit, N, Dt), Qb = R.B.step({Root.out(R.A.at), Root.rot * Qa, Root.scale}, Hit, N, Dt);
		P[A] = FTransform(Rot(Qa), Ra.GetLocation()); P[B] = FTransform(Rot(Qb), Rb.GetLocation());
	}
}

// 几段动作按比重混成一个姿势
static void Mix(FAnimationPoseData& Out, const FBoneContainer& Box, const FBlendedCurve& Curve, TArrayView<const FJmcLayer> Layers) {
	const int32 N = Layers.Num();
	if (N == 1) { Layers[0].Clip->GetAnimationPose(Out, FAnimExtractContext(double(Layers[0].Time), false)); return; }
	TArray<FCompactPose, TInlineAllocator<8>> Poses; Poses.SetNum(N);
	TArray<FBlendedCurve, TInlineAllocator<8>> Curves; Curves.SetNum(N);
	TArray<UE::Anim::FStackAttributeContainer, TInlineAllocator<8>> Attributes; Attributes.SetNum(N);
	TArray<float, TInlineAllocator<8>> Weights; Weights.SetNum(N);
	float Sum = 0;
	for (const FJmcLayer& L : Layers) Sum += L.Weight;
	for (int32 i = 0; i < N; i++) {
		Poses[i].SetBoneContainer(&Box);
		Curves[i].InitFrom(Curve);
		FAnimationPoseData Data(Poses[i], Curves[i], Attributes[i]);
		Layers[i].Clip->GetAnimationPose(Data, FAnimExtractContext(double(Layers[i].Time), false));
		Weights[i] = Layers[i].Weight / Sum;
	}
	FAnimationRuntime::BlendPosesTogether(Poses, Curves, Attributes, Weights, Out);
}

bool FJmcAnimProxy::Evaluate(FPoseContext& Output) {
	if (Layers.IsEmpty()) { Output.ResetToRefPose(); return true; }
	FAnimationPoseData Out(Output); Mix(Out, Output.Pose.GetBoneContainer(), Output.Curve, Layers);
	for (const FJmcTwist& T : Twists) Twist(Output.Pose, T);
	if (FMath::Abs(Turn) > 0.002f) { Shares(Output.Pose.GetBoneContainer(), Share); TurnBody(Output.Pose, Share, Turn, Aim); }
	if (bRibbons) Swing(Output.Pose);
	return true;
}

// ---------- a living face ----------
void FJmcFaceProxy::PreUpdate(UAnimInstance* Instance, float DeltaSeconds) {
	FAnimInstanceProxy::PreUpdate(Instance, DeltaSeconds);
	const UJmcFace* A = CastChecked<UJmcFace>(Instance); Mood = A->Mood; From.Reset();
	const USkeletalMeshComponent* B = A->Body; const USkeletalMesh* M = B ? B->GetSkeletalMeshAsset() : nullptr; if (!M) return;
	From.Append(B->GetComponentSpaceTransforms());
	if (Whose != M) { Whose = M; Names.Reset(); Same.Reset(); const FReferenceSkeleton& R = M->GetRefSkeleton(); for (int32 i = 0; i < R.GetNum(); i++) Names.Add(R.GetBoneName(i), i); }
}
// Epic's facial controls. Pairs are named ...L and ...R
struct FJmcControl { FName L, R; explicit FJmcControl(const TCHAR* N, bool bPair = true) : L(*(FString(TEXT("CTRL_expressions_")) + N + (bPair ? TEXT("L") : TEXT("")))), R(bPair ? FName(*(FString(TEXT("CTRL_expressions_")) + N + TEXT("R"))) : NAME_None) {} };
static void Express(FBlendedCurve& C, const jmc::Mood& M) {
	static const FJmcControl Blink(TEXT("eyeBlink")), Left(TEXT("eyeLookLeft")), Right(TEXT("eyeLookRight")), Up(TEXT("eyeLookUp")), Down(TEXT("eyeLookDown")), Brow(TEXT("browDown")), BrowIn(TEXT("browLateral")), Squint(TEXT("eyeSquintInner")), Cheek(TEXT("eyeCheekRaise")),
		Nose(TEXT("noseWrinkle")), Stretch(TEXT("mouthStretch")), Corner(TEXT("mouthCornerPull")), Dimple(TEXT("mouthDimple")), Lip(TEXT("mouthUpperLipRaise")), Under(TEXT("mouthLowerLipDepress")), BrowUp(TEXT("browRaiseOuter")), Jaw(TEXT("jawOpen"), false);
	const auto Set = [&](const FJmcControl& K, double V, double Skew = 0) { V = FMath::Clamp(V, 0.0, 1.0); C.Set(K.L, float(V * (1 + Skew))); if (!K.R.IsNone()) C.Set(K.R, float(V * (1 - Skew))); };
	const double O = M.shout, E = M.effort, S = M.smile, G = M.laugh * (1 - O);
	Set(Blink, FMath::Max(M.lids, 0.12 * E + 0.10 * S)); Set(Left, M.lookX); Set(Right, -M.lookX); Set(Up, M.lookY); Set(Down, -M.lookY);
	Set(Brow, 0.55 * E, 0.08); Set(BrowIn, 0.35 * E); Set(Squint, 0.45 * E + 0.22 * S + 0.20 * O); Set(Cheek, 0.20 * E + 0.62 * S); Set(Nose, 0.28 * E + 0.18 * O); Set(Stretch, 0.30 * E + 0.16 * O); Set(Under, 0.18 * E + 0.12 * G + 0.42 * O);
	Set(Corner, 0.78 * S * (1 - 0.40 * O), 0.05); Set(Dimple, 0.18 * S); Set(Lip, 0.14 * E + 0.24 * G + 0.34 * O); Set(BrowUp, 0.14 * S + 0.30 * O); Set(Jaw, 0.05 * M.air + 0.05 * E + 0.24 * G + 0.62 * O);
}
bool FJmcFaceProxy::Evaluate(FPoseContext& Output) {
	Output.ResetToRefPose(); FCompactPose& P = Output.Pose; const FBoneContainer& Box = P.GetBoneContainer(); const int32 N = P.GetNumBones();
	if (Same.Num() != N) { Same.Init(INDEX_NONE, N); for (const FCompactPoseBoneIndex I : P.ForEachBoneIndex()) if (const int32* K = Names.Find(Box.GetReferenceSkeleton().GetBoneName(Box.MakeMeshPoseIndex(I).GetInt()))) Same[I.GetInt()] = *K; }
	for (const FCompactPoseBoneIndex I : P.ForEachBoneIndex()) {
		const int32 K = Same[I.GetInt()]; if (!From.IsValidIndex(K)) continue;
		const int32 Up = P.GetParentBoneIndex(I).GetInt(), Q = Up == INDEX_NONE ? INDEX_NONE : Same[Up];
		if (Up == INDEX_NONE) P[I] = From[K]; else if (From.IsValidIndex(Q)) P[I] = From[K].GetRelativeTransform(From[Q]);
	}
	Express(Output.Curve, Mood); return true;
}

// ---------- 岸上的人 ----------
FBoneContainer FJmcRig::Bones(const USkeletalMesh& Mesh) {
	TArray<FBoneIndexType> All; for (int32 i = 0; i < Mesh.GetRefSkeleton().GetNum(); i++) All.Add(FBoneIndexType(i));
	FBoneContainer Box; Box.InitializeTo(All, UE::Anim::FCurveFilterSettings(UE::Anim::ECurveFilterMode::DisallowAll), Mesh);
	return Box;
}
FJmcRig::FJmcRig(const FBoneContainer& Bones) : Box(Bones) { Shares(Box, Share); }
void FJmcRig::Pose(const FJmcWant& W, TArray<FTransform>& Out) const {
	FMemMark Mark(FMemStack::Get());        // 下面这些数组都从这个线程的临时内存里拿，出去时一起还
	FCompactPose P; P.SetBoneContainer(&Box); FBlendedCurve Curve; Curve.InitFrom(Box); UE::Anim::FStackAttributeContainer Attributes;
	if (W.Layers.IsEmpty()) P.ResetToRefPose(); else { FAnimationPoseData Data(P, Curve, Attributes); Mix(Data, Box, Curve, W.Layers); }
	for (const FJmcTwist& T : W.Twists) Twist(P, T);
	if (FMath::Abs(W.Turn) > 0.002f) TurnBody(P, Share, W.Turn, W.Aim);
	for (const FCompactPoseBoneIndex I : P.ForEachBoneIndex()) { const int32 Up = P.GetParentBoneIndex(I).GetInt(); Out[I.GetInt()] = Up == INDEX_NONE ? P[I] : P[I] * Out[Up]; }   // 骨头一根不少，紧凑编号就是网格里的编号；父在子前
}

UJmcPerson::UJmcPerson() { PrimaryComponentTick.bCanEverTick = false; bComponentUseFixedSkelBounds = true; }
bool UJmcPerson::AllocateTransformData() {
	if (!Super::AllocateTransformData()) return false;            // 手里的东西：用人的骨头，自己没有
	const FReferenceSkeleton& R = GetSkinnedAsset()->GetRefSkeleton(); TArray<FTransform>& Out = GetEditableComponentSpaceTransforms();
	for (int32 i = 0; i < Out.Num(); i++) { const int32 Up = R.GetParentIndex(i); Out[i] = Up == INDEX_NONE ? R.GetRefBonePose()[i] : R.GetRefBonePose()[i] * Out[Up]; }   // 还没算过姿势：先摆成静止的样子
	bNeedToFlipSpaceBaseBuffers = true; FinalizeBoneTransform();
	return true;
}
void UJmcPerson::Show() { bNeedToFlipSpaceBaseBuffers = true; FinalizeBoneTransform(); MarkRenderDynamicDataDirty(); }
