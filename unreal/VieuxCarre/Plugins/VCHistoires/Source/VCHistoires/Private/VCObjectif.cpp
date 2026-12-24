// Registre des types d'objectifs.
#include "VCObjectif.h"
#include "Modules/ModuleManager.h"

namespace
{
	TMap<FName, FVCFabriqueObjectif>& Registre()
	{
		static TMap<FName, FVCFabriqueObjectif> R;
		return R;
	}
}

void VCEnregistrerObjectif(const FName& Type, FVCFabriqueObjectif Fabrique) { Registre().Add(Type, MoveTemp(Fabrique)); }

TSharedPtr<FVCObjectif> VCCreerObjectif(const FName& Type)
{
	const FVCFabriqueObjectif* F = Registre().Find(Type);
	return F ? TSharedPtr<FVCObjectif>((*F)()) : nullptr;
}

IMPLEMENT_MODULE(FDefaultModuleImpl, VCHistoires);
