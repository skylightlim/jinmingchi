// 核心坐标（米，x 沿赛道、y 向上、z 朝观众，右手系）→ Unreal（厘米，左手系，z 向上）。
// 和引擎导入 glTF 时的换法一样，所以按核心坐标做好的 .glb 导进来直接对得上。
#pragma once
#include "CoreMinimal.h"
#include "JmcHud.h"
#include "JmcMath.h"

namespace JmcUe {
inline FVector Dir(const jmc::V3& P) { return FVector(P.x, P.z, P.y); }
inline FVector Pos(const jmc::V3& P) { return Dir(P) * 100.0; }
inline FQuat Rot(const jmc::Quat& Q) { return FQuat(-Q.x, -Q.z, -Q.y, Q.w); }
inline jmc::Quat Core(const FQuat& Q) { return {-Q.X, -Q.Z, -Q.Y, Q.W}; }
inline FQuat Yaw(double A) { return Rot(jmc::Quat::yaw(A)); }
inline jmc::V3 FromUe(const FVector& P) { return {P.X / 100, P.Z / 100, P.Y / 100}; }
inline FString Str(const std::string& S) { return FString(UTF8_TO_TCHAR(S.c_str())); }
inline std::string Std(const FString& S) { return std::string(TCHAR_TO_UTF8(*S)); }
// 界面颜色：核心给的是 sRGB，Slate 要线性的
inline FLinearColor Ui(const jmc::Rgba& C) { FLinearColor L = FLinearColor::FromSRGBColor(FColor(uint8(C.r * 255 + 0.5), uint8(C.g * 255 + 0.5), uint8(C.b * 255 + 0.5))); L.A = float(C.a); return L; }
inline FLinearColor Hex(unsigned H) { return FLinearColor::FromSRGBColor(FColor(uint8(H >> 16), uint8(H >> 8), uint8(H))); }
} // namespace JmcUe
