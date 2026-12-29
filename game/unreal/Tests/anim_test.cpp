// 把 Unreal/JmcAnim.cpp 真的跑起来：引擎的数学照它的规矩另写一份（Ue.h 里只有名字），骨架、动作用真的。标准答案 golden-pose.py 另算。用法：anim_test 标准答案目录
#include "../Source/JinMingChi/Unreal/JmcAnim.cpp"
#include "JmcJson.h"
#include "testing.h"
#include <map>

// ---------- 引擎的数学：行向量，A * B 是先 A 后 B；四元数相乘是先右后左 ----------
FVector FVector::operator+(const FVector& o) const { return {X + o.X, Y + o.Y, Z + o.Z}; } FVector FVector::operator-(const FVector& o) const { return {X - o.X, Y - o.Y, Z - o.Z}; } FVector FVector::operator*(double k) const { return {X * k, Y * k, Z * k}; } FVector FVector::operator*(const FVector& o) const { return {X * o.X, Y * o.Y, Z * o.Z}; }
const FVector FVector::ZeroVector{0, 0, 0}; const FQuat FQuat::Identity{0, 0, 0, 1};
FQuat FQuat::operator*(const FQuat& b) const { return {W * b.X + X * b.W + Y * b.Z - Z * b.Y, W * b.Y - X * b.Z + Y * b.W + Z * b.X, W * b.Z + X * b.Y - Y * b.X + Z * b.W, W * b.W - X * b.X - Y * b.Y - Z * b.Z}; }
FVector FQuat::RotateVector(const FVector& v) const { const jmc::V3 r = jmc::Quat{X, Y, Z, W}.rotate({v.X, v.Y, v.Z}); return {r.x, r.y, r.z}; }
static FQuat Back(const FQuat& q) { return {-q.X, -q.Y, -q.Z, q.W}; } static FVector Over(const FVector& a, const FVector& b) { return {a.X / b.X, a.Y / b.Y, a.Z / b.Z}; }
FTransform::FTransform(const FQuat& q) : R(q) {} FTransform::FTransform(const FVector& t) : T(t) {} FTransform::FTransform(const FQuat& q, const FVector& t, const FVector& s) : R(q), T(t), S(s) {}
FVector FTransform::GetLocation() const { return T; } void FTransform::SetLocation(const FVector& v) { T = v; } FQuat FTransform::GetRotation() const { return R; } void FTransform::SetRotation(const FQuat& q) { R = q; } void FTransform::AddToTranslation(const FVector& v) { T = T + v; } FVector FTransform::GetScale3D() const { return S; }
FVector FTransform::TransformPosition(const FVector& v) const { return R.RotateVector(S * v) + T; } FTransform FTransform::operator*(const FTransform& b) const { return FTransform(b.R * R, b.TransformPosition(T), S * b.S); } void FTransform::operator*=(const FTransform& b) { *this = *this * b; }
FTransform FTransform::GetRelativeTransform(const FTransform& b) const { return FTransform(Back(b.R) * R, Over(Back(b.R).RotateVector(T - b.T), b.S), Over(S, b.S)); } void FTransform::NormalizeRotation() { const double l = std::sqrt(R.X * R.X + R.Y * R.Y + R.Z * R.Z + R.W * R.W); R = {R.X / l, R.Y / l, R.Z / l, R.W / l}; }
FMatrix FTransform::ToMatrixWithScale() const { FMatrix m; const FVector a[] = {R.RotateVector({S.X, 0, 0}), R.RotateVector({0, S.Y, 0}), R.RotateVector({0, 0, S.Z}), T}; for (int i = 0; i < 4; i++) { m.M[i][0] = a[i].X; m.M[i][1] = a[i].Y; m.M[i][2] = a[i].Z; m.M[i][3] = i == 3; } return m; }
double FMatrix::Determinant() const { const auto& m = M; return m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]); }
FMatrix FMatrix::operator*(const FMatrix& b) const { FMatrix r; for (int i = 0; i < 4; i++) for (int j = 0; j < 4; j++) { r.M[i][j] = 0; for (int k = 0; k < 4; k++) r.M[i][j] += M[i][k] * b.M[k][j]; } return r; }
FScaleMatrix::FScaleMatrix(const FVector& s) { for (auto& r : M) for (double& v : r) v = 0; M[0][0] = s.X; M[1][1] = s.Y; M[2][2] = s.Z; M[3][3] = 1; }
FTransform::FTransform(const FMatrix& a) {
  double m[3][3], s[3]; for (int i = 0; i < 3; i++) { s[i] = std::sqrt(a.M[i][0] * a.M[i][0] + a.M[i][1] * a.M[i][1] + a.M[i][2] * a.M[i][2]); for (int j = 0; j < 3; j++) m[i][j] = a.M[i][j] / s[i]; } if (a.Determinant() < 0) { s[0] = -s[0]; for (double& v : m[0]) v = -v; }
  const double t = m[0][0] + m[1][1] + m[2][2]; if (t > 0) { const double k = std::sqrt(t + 1) * 2; R = {(m[1][2] - m[2][1]) / k, (m[2][0] - m[0][2]) / k, (m[0][1] - m[1][0]) / k, k / 4}; } else { int i = m[1][1] > m[0][0] ? 1 : 0; if (m[2][2] > m[i][i]) i = 2; const int j = (i + 1) % 3, l = (j + 1) % 3; const double k = std::sqrt(m[i][i] - m[j][j] - m[l][l] + 1) * 2; double q[3]; q[i] = k / 4; q[j] = (m[i][j] + m[j][i]) / k; q[l] = (m[i][l] + m[l][i]) / k; R = {q[0], q[1], q[2], (m[j][l] - m[l][j]) / k}; }
  T = {a.M[3][0], a.M[3][1], a.M[3][2]}; S = {s[0], s[1], s[2]};
}
template <class T> T FMath::Min(T a, T b) { return b < a ? b : a; } template <class T> T FMath::Abs(T a) { return a < 0 ? -a : a; } template <class T> T FMath::Lerp(T a, T b, double t) { return T(a + (b - a) * t); }
static char16_t Low(char16_t c) { return c >= 'A' && c <= 'Z' ? char16_t(c + 32) : c; }
FString::FString(const TCHAR* s) : S(s) {} const TCHAR* FString::operator*() const { return S.c_str(); } FString operator+(const FString& a, const TCHAR* b) { FString r; r.S = a.S + b; return r; }
FString FString::Replace(const TCHAR* a, const TCHAR* b) const { FString r = *this; const std::u16string x(a); for (size_t i; (i = r.S.find(x)) != std::u16string::npos;) r.S.replace(i, x.size(), b); return r; }
FName::FName(const TCHAR* s) : S(s) {} FName::FName(const FString& s) : S(s.S) {} bool FName::IsNone() const { return S.empty(); } FString FName::ToString() const { return FString(S.c_str()); } bool FName::operator==(const FName& o) const { return S.size() == o.S.size() && std::equal(S.begin(), S.end(), o.S.begin(), [](char16_t a, char16_t b) { return Low(a) == Low(b); }); }
const TCHAR* Utf8To(const char* s) { static std::u16string b[8]; static int n; std::u16string& x = b[n++ & 7]; x.assign(s, s + std::strlen(s)); return x.c_str(); } const char* ToUtf8(const TCHAR* s) { static std::string b[8]; static int n; std::string& x = b[n++ & 7]; x.clear(); while (*s) x += char(*s++); return x.c_str(); }
FAnimInstanceProxy* UAnimInstance::CreateAnimInstanceProxy() { return nullptr; } void UAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy*) {} template <class T> T* CastChecked(UObject* o) { return static_cast<T*>(o); }
void FBlendedCurve::InitFrom(const FBlendedCurve&) {} void FBlendedCurve::InitFrom(const FBoneContainer&) {} void FBoneContainer::InitializeTo(const TArray<FBoneIndexType>&, const UE::Anim::FCurveFilterSettings&, const UObject&) {} FMemStack& FMemStack::Get() { static FMemStack s; return s; }
static FReferenceSkeleton NONE_; static TArray<FTransform> SPACE_; const FReferenceSkeleton& USkinnedAsset::GetRefSkeleton() const { return NONE_; } USkinnedAsset* USkinnedMeshComponent::GetSkinnedAsset() const { return nullptr; } TArray<FTransform>& USkinnedMeshComponent::GetEditableComponentSpaceTransforms() { return SPACE_; } bool USkinnedMeshComponent::AllocateTransformData() { return false; } void USkinnedMeshComponent::FinalizeBoneTransform() {} void USkinnedMeshComponent::RefreshBoneTransforms(FActorComponentTickFunction*) {} void UActorComponent::MarkRenderDynamicDataDirty() {}
 void FPoseContext::ResetToRefPose() { Pose.P = Pose.Box->Ref; }
static std::map<const UAnimSequence*, std::vector<FTransform>> CLIP; void UAnimSequence::GetAnimationPose(FAnimationPoseData& d, const FAnimExtractContext&) const { d.Pose->P = CLIP[this]; }
void FAnimationRuntime::BlendPosesTogether(TArrayView<const FCompactPose> p, TArrayView<const FBlendedCurve>, TArrayView<const UE::Anim::FStackAttributeContainer>, TArrayView<const float> w, FAnimationPoseData& d) {
  auto& o = d.Pose->P; o = p.p[0].P; for (size_t b = 0; b < o.size(); b++) { FVector t{0, 0, 0}; FQuat q{0, 0, 0, 0}; for (int i = 0; i < p.n; i++) { const FTransform& x = p.p[i].P[b]; const double k = double(w.p[i]), s = x.R.X * q.X + x.R.Y * q.Y + x.R.Z * q.Z + x.R.W * q.W < 0 ? -k : k; t = t + x.T * k; q = {q.X + x.R.X * s, q.Y + x.R.Y * s, q.Z + x.R.Z * s, q.W + x.R.W * s}; } o[b] = FTransform(q, t); o[b].NormalizeRotation(); }
}
static FTransform COMP; static float DT = 1 / 60.f; const FTransform& FAnimInstanceProxy::GetComponentTransform() const { return COMP; } float FAnimInstanceProxy::GetDeltaSeconds() const { return DT; }

// ---------- 测试 ----------
using namespace jmc; using namespace JmcUe;
struct Rig { FBoneContainer box; UAnimSequence clip; std::vector<double> want; };
static std::vector<FTransform> read(const Json& a) { std::vector<FTransform> r; for (const Json& j : a.items()) { const auto& n = j.items(); r.emplace_back(Rot(Quat{n[3].num(), n[4].num(), n[5].num(), n[6].num()}), Pos({n[0].num(), n[1].num(), n[2].num()})); } return r; }
static FTransform model(const FCompactPose& p, int i) { return InModel(p, FCompactPoseBoneIndex(i)); }

int main(int argc, char** argv) {
  const std::string s = slurp(std::string(argc > 1 ? argv[1] : "golden") + "/pose.json"); Json G; const bool got = Json::parse(s.data(), s.size(), G); OK("姿势：标准答案读得进来", got && G.items().size() == 5); if (!got) return finish();
  std::vector<std::unique_ptr<Rig>> rigs;
  for (const Json& c : G.items()) {
    Rig& r = *rigs.emplace_back(std::make_unique<Rig>()); const bool under = c["name"].str().rfind("Rower", 0) == 0;       // 桨手：骨头名里的点当作已经被换成下划线
    for (const Json& n : c["bones"].items()) { FString x(UTF8_TO_TCHAR(n.str().c_str())); r.box.Skel.Names.emplace_back(under ? x.Replace(TEXT("."), TEXT("_")) : x); }
    for (const Json& n : c["up"].items()) r.box.Up.push_back(int(n.num())); r.box.Ref = read(c["rest"]); CLIP[&r.clip] = read(c["pose"]); const auto want = read(c["want"]);
    UJmcAnim a; FJmcLayer l; l.Clip = &r.clip; l.Weight = 1; a.Layers.Add(l); const double yaw = c["yaw"].num(), lean = c["lean"].num(); a.Aim = float(c["aim"].num());
    if (c["bend"].items().empty()) a.Turn = float(yaw); else for (const Joint& j : c["name"].str().find("Press") != std::string::npos ? std::vector<Joint>(PRESS_TURN, PRESS_TURN + 3) : std::vector<Joint>(RUN_TURN, RUN_TURN + 4)) a.Twists.Add({FName(UTF8_TO_TCHAR(j.bone)), NAME_None, Yaw(yaw * j.yaw) * Rot(Quat::axis({0, 0, 1}, -lean * j.lean)), FVector::ZeroVector});
    FJmcAnimProxy p; p.PreUpdate(&a, DT); FPoseContext out; out.Pose.SetBoneContainer(&r.box); p.Evaluate(out); double dp = 0, dr = 0, moved = 0;
    for (int i = 0; i < out.Pose.GetNumBones(); i++) { const FTransform m = model(out.Pose, i); const FVector d = m.T - want[size_t(i)].T; dp = std::max(dp, std::sqrt(d.X * d.X + d.Y * d.Y + d.Z * d.Z)); const FQuat q = Back(want[size_t(i)].R) * m.R; dr = std::max(dr, 2 * std::atan2(std::sqrt(q.X * q.X + q.Y * q.Y + q.Z * q.Z), std::fabs(q.W))); FCompactPose raw; raw.Box = &r.box; raw.P = CLIP[&r.clip]; const FVector e = model(raw, i).T - m.T; moved = std::max(moved, std::sqrt(e.X * e.X + e.Y * e.Y + e.Z * e.Z)); }
    OK("姿势：" + c["name"].str() + " 每根骨头都和网页版的转法一样", dp < 0.01 && dr < 2e-4 && (yaw == 0 || moved > 3), "位置差 %.4f 厘米，角度差 %.4f°，转身挪了 %.1f 厘米", dp, dr * 180 / kPi, moved);
  }
  // 飘带：船一窜一窜地走。左边的桨手直接算；右边镜像的桨手（整个世界照镜子）骨头转得应该一模一样；再拿核心的弹簧自己算一遍对数
  Rig& r = *rigs.back(); UJmcAnim a; FJmcLayer l; l.Clip = &r.clip; l.Weight = 1; a.Layers.Add(l); a.bRibbons = true; FJmcAnimProxy left, right; const auto at = [&](const char* n) { return r.box.GetPoseBoneIndexForBoneName(FName(UTF8_TO_TCHAR(n))); };
  const char* N[] = {"band0a", "band0b", "sash1a", "sash1b"}; double same = 0, mine = 0, swing = 0; Spring A[2], B[2]; FCompactPose raw; raw.Box = &r.box; raw.P = CLIP[&r.clip]; Quat first[2];
  for (int f = 0; f < 420; f++) {
    const double t = f / 60.0; const FTransform C(Rot(Quat::yaw(0.4 * std::sin(t * 0.8)) * Quat::axis({0, 0, 1}, 0.12 * std::sin(t * 5))), Pos({3 * t + 0.12 * std::sin(t * 7), 0.3 + 0.03 * std::sin(t * 3), 0.2 * std::sin(t)}), FVector(1.03));
    const FMatrix m = FScaleMatrix(FVector(1, -1, 1)) * C.ToMatrixWithScale() * FScaleMatrix(FVector(1, -1, 1)); const FTransform rot(m), mirror(rot.R, rot.T, FVector(1.03, -1.03, 1.03));       // 引擎里镜像的那个人：Y 方向的缩放是负的
    FPoseContext x, y; x.Pose.SetBoneContainer(&r.box); y.Pose.SetBoneContainer(&r.box); COMP = C; left.PreUpdate(&a, DT); left.Evaluate(x); COMP = mirror; right.PreUpdate(&a, DT); right.Evaluate(y);
    for (const char* n : N) { const FQuat p = x.Pose.P[size_t(at(n))].R, q = y.Pose.P[size_t(at(n))].R; same = std::max({same, std::fabs(p.X - q.X), std::fabs(p.Y - q.Y), std::fabs(p.Z - q.Z), std::fabs(p.W - q.W)}); }
    for (int k = 0; k < 2; k++) {
      const int ia = at(N[2 * k]), ib = at(N[2 * k + 1]); const auto place = [&](int i) { const FTransform w = model(raw, i) * C; return Place{FromUe(w.T), Core(w.R), w.S.X}; }; const Place up = place(r.box.Up[size_t(ia)]); std::vector<Ball> balls; if (k) for (const Knob& q : LAP_KNOBS) balls.push_back({place(at(std::string(q.bone).replace(5, 1, "_").c_str())).out({0, q.y, 0}), q.r}); else for (const Knob& q : HEAD_KNOBS) balls.push_back({place(at(q.bone)).out({0, q.y, 0}), q.r});
      if (!f) { const FTransform &ra = r.box.Ref[size_t(ia)], &rb = r.box.Ref[size_t(ib)]; A[k].set = B[k].set = k ? SASH : BAND; A[k].at = FromUe(ra.T); A[k].rest = Core(ra.R); A[k].child = B[k].at = FromUe(rb.T); B[k].rest = Core(rb.R); B[k].child = B[k].at.norm() * (k ? 0.12 : 0.07); A[k].still(up); B[k].still({up.out(A[k].at), up.rot * A[k].rest, up.scale}); }
      const Quat qa = A[k].step(up, balls.data(), int(balls.size()), double(DT)), qb = B[k].step({up.out(A[k].at), up.rot * qa, up.scale}, balls.data(), int(balls.size()), double(DT)); const Quat ga = Core(x.Pose.P[size_t(ia)].R), gb = Core(x.Pose.P[size_t(ib)].R); if (!f) first[k] = qa;
      mine = std::max({mine, std::fabs(ga.x - qa.x), std::fabs(ga.y - qa.y), std::fabs(ga.z - qa.z), std::fabs(gb.x - qb.x), std::fabs(gb.w - qb.w)}); const Quat d = first[k].conj() * qa; swing = std::max(swing, 2 * std::acos(std::min(1.0, std::fabs(d.w))));
    }
  }
  OK("飘带：镜像的桨手甩得和镜子里一样", same < 1e-6, "差 %.2g", same); OK("飘带：骨头转角和核心里自己算的一样", mine < 1e-5, "差 %.2g", mine); OK("飘带：真的在甩", swing > 0.15, "最多 %.1f°", swing * 180 / kPi);
  return finish();
}
