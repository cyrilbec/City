// Regarder à la souris. Un clic la capture (mouvement brut, sans l'accélération de Windows) ; en glissant, bouton enfoncé, on tourne la
// tête sans la capturer. Les mouvements s'ajoutent à marche.regarde(), qui les étale sur quelques centièmes de seconde.
const PAS = 0.09;          // degrés par point de souris, à la sensibilité 1
const SEUIL = 4;           // points à partir desquels un clic devient un glissement

export class Souris {
  constructor(toile, marche, message) {
    this.toile = toile; this.marche = marche; this.message = message;
    this.sens = Math.min(4, Math.max(0.2, +localStorage.getItem('visite.souris') || 1));
    this.inverse = localStorage.getItem('visite.souris.inverse') === '1';
    this.appui = null; this.avantClic = () => {};
    toile.style.cursor = 'grab'; toile.style.touchAction = 'none';
    toile.addEventListener('contextmenu', (e) => e.preventDefault());
    toile.addEventListener('pointerdown', (e) => {
      document.activeElement?.blur();          // une liste ou une réglette gardait les touches de déplacement
      if (this.capturee || e.button === 1) return;
      this.appui = { id: e.pointerId, x: e.clientX, y: e.clientY, total: 0, glisse: false, bouton: e.button };
      toile.setPointerCapture(e.pointerId);
    });
    toile.addEventListener('pointermove', (e) => {
      const a = this.appui;
      if (!a || e.pointerId !== a.id) return;
      const dx = e.clientX - a.x, dy = e.clientY - a.y;
      a.x = e.clientX; a.y = e.clientY; a.total += Math.abs(dx) + Math.abs(dy);
      if (!a.glisse && a.total > SEUIL) { a.glisse = true; toile.style.cursor = 'grabbing'; }
      if (a.glisse) this.tourne(dx, dy, 1.6);
    });
    const fin = (e) => {
      const a = this.appui;
      if (!a || e.pointerId !== a.id) return;
      this.appui = null; toile.style.cursor = 'grab';
      if (e.type === 'pointerup' && !a.glisse && a.bouton === 0) { this.avantClic(); this.capture(); }
    };
    toile.addEventListener('pointerup', fin);
    toile.addEventListener('pointercancel', fin);
    document.addEventListener('mousemove', (e) => {
      if (!this.capturee) return;
      // Chrome envoie parfois un bond isolé juste après la capture : on l'ignore
      if (Math.abs(e.movementX) > innerWidth * 0.4 || Math.abs(e.movementY) > innerHeight * 0.4) return;
      this.tourne(e.movementX, e.movementY, 1);
    });
    toile.addEventListener('wheel', (e) => {
      e.preventDefault();
      marche.facteur = Math.min(8, Math.max(0.2, marche.facteur * (e.deltaY < 0 ? 1.2 : 1 / 1.2)));
      message(`Vitesse de déplacement × ${marche.facteur.toFixed(1).replace('.', ',')}`, 1200);
    }, { passive: false });
  }

  get capturee() { return document.pointerLockElement === this.toile; }

  tourne(dx, dy, k) { const q = PAS * this.sens * k; this.marche.regarde(-dx * q, dy * q * (this.inverse ? 1 : -1)); }

  async capture() {
    if (this.capturee) return;
    try { await this.toile.requestPointerLock({ unadjustedMovement: true }); return; } catch (e) {
      if (e.name === 'NotSupportedError') {          // pas de mouvement brut ici : capture ordinaire
        try { await this.toile.requestPointerLock(); return; } catch { /* message ci-dessous */ }
      }
    }
    // le navigateur refuse la capture pendant environ une seconde après Échap, et certains panneaux la refusent toujours
    this.message('Souris non capturée : reclique dans une seconde, ou glisse bouton enfoncé pour regarder.', 3500);
  }

  regle(sens, inverse = this.inverse) {
    this.sens = Math.min(4, Math.max(0.2, Math.round(sens * 20) / 20)); this.inverse = inverse;
    localStorage.setItem('visite.souris', this.sens); localStorage.setItem('visite.souris.inverse', inverse ? '1' : '0');
    this.surReglage?.();
  }
}
