// Tests d'automatisation : UnrealEditor-Cmd VieuxCarre.uproject -ExecCmds="Automation RunTests VCHistoire;Quit" -unattended -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FVCHVide, "VCHistoire.Vide", EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)
bool FVCHVide::RunTest(const FString&) { return TestTrue(TEXT("le test tourne"), true); }
#endif
