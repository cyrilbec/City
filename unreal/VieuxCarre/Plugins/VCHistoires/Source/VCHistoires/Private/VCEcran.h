// Interface des histoires : objectif, invites, sous-titres, jauge, bandes de cinéma, cartons, fiches d'examen ; carnet (J).
#pragma once

#include "Templates/SharedPointer.h"

class SWidget;
class UVCHistoiresSousSysteme;

TSharedRef<SWidget> VCCreerEcran(UVCHistoiresSousSysteme* S);
TSharedRef<SWidget> VCCreerCarnet(UVCHistoiresSousSysteme* S);
