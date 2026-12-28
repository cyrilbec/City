// Les matières : l'esprit de unreal/scripts/montagne.py (M_MSol, feuillages, arbres lointains) sur les matériaux standard de three.
import * as THREE from 'three';

export const U = {          // uniformes partagés par toutes les matières
  temps: { value: 0 }, soleil: { value: new THREE.Vector3(0.4, 0.7, 0.5) }, couleurSoleil: { value: new THREE.Color(1, 0.95, 0.88) },
  textures: { value: null }, normales: { value: null }, couchesSol: { value: null }, normalesSol: { value: null }, surligne: { value: 0 }, oeil: { value: new THREE.Vector3() },
};

// brume de l'air : plus dense au fond des vallées, dorée vers le soleil
export function brume() {
  const C = THREE.ShaderChunk;
  C.fog_pars_vertex = `#ifdef USE_FOG
  varying vec3 vBrume;
#endif`;
  C.fog_vertex = `#ifdef USE_FOG
  { vec4 pm = vec4(transformed, 1.0);
  #ifdef USE_BATCHING
    pm = batchingMatrix * pm;
  #endif
  #ifdef USE_INSTANCING
    pm = instanceMatrix * pm;
  #endif
  vBrume = (modelMatrix * pm).xyz; }
#endif`;
  C.fog_pars_fragment = `#ifdef USE_FOG
  uniform vec3 fogColor;
  uniform float fogDensity;
  varying vec3 vBrume;
#endif`;
  C.fog_fragment = `#ifdef USE_FOG
  { vec3 v = vBrume - cameraPosition; float d = length(v);
    float h = max(0.0, 0.5 * (vBrume.y + cameraPosition.y));
    float f = 1.0 - exp(-max(d - 130.0, 0.0) * fogDensity * (0.55 + 0.9 * exp(-h / 190.0)));
    vec3 lointain = mix(fogColor * vec3(0.70, 0.84, 1.10), fogColor, exp(-d * 0.00025));
    gl_FragColor.rgb = mix(gl_FragColor.rgb, lointain, f * 0.92); }
#endif`;
}

export const BRUIT = `
float hh(vec2 p){ p=fract(p*vec2(.1031,.1030)); p+=dot(p,p.yx+33.33); return fract((p.x+p.y)*p.y); }
vec2 hh2(vec2 p){ return vec2(hh(p), hh(p+17.7)); }
float bn(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f); return mix(mix(hh(i),hh(i+vec2(1,0)),f.x), mix(hh(i+vec2(0,1)),hh(i+1.),f.x), f.y); }
float nuage(vec2 p){ float a=bn(p*.0000165+vec2(3.7,1.9))*.65+bn(p*.000047+7.3)*.35; return smoothstep(.47,.66,a); }
vec3 pal(float t){ t=clamp(t,0.,1.);
  vec3 c=mix(vec3(.026,.047,.017), vec3(.082,.088,.024), smoothstep(.07,.24,t));
  c=mix(c, vec3(.33,.205,.032), smoothstep(.27,.41,t));
  c=mix(c, vec3(.155,.092,.040), smoothstep(.43,.50,t));
  c=mix(c, vec3(.34,.105,.016), smoothstep(.55,.66,t));
  c=mix(c, vec3(.19,.032,.016), smoothstep(.71,.82,t));
  c=mix(c, vec3(.098,.054,.031), smoothstep(.85,.96,t));
  return c; }
float gris(vec3 c){ return dot(c, vec3(.3,.59,.11)); }
`;

// couleur d'un feuillage, d'un brin d'herbe, d'un arbre lointain... d'après le genre du sommet et la teinte de la copie
const TEINTES = `
vec3 teinteGenre(float genre, vec3 vc, float par, float ton, vec3 monde){
  vec2 wp = monde.xz*100.0;
  if (genre < 1.5) {          // feuillage modelé des feuillus : érable 0, bouleau 1, chêne 2
    float t = ton;
    if (par > 1.5) t = mix(.05, 1.0, smoothstep(.05,.95,ton)); else if (par > .5) t = ton*.62;
    t += (vc.g-.5)*.20 + (vc.r-.5)*.14;
    vec3 c = pal(t);
    if (par > 1.5) c = mix(c, vec3(.17,.075,.022), .30)*.92;
    if (par > .5 && par < 1.5) c *= vec3(1.15,1.15,1.0);
    c *= (.72+.56*vc.r) * mix(.62, 1.10, clamp(vc.b*1.4,0.,1.));
    return c * (.74+.48*fract(ton*9.7));
  }
  if (genre < 2.5) {          // aiguilles ; par = 1 : feuillages et cannes des autres ateliers, à leur propre couleur
    if (par > .5) return vc*(.80+.40*ton);
    vec3 c = vc * mix(vec3(.50,.66,.60), vec3(1.02,.92,.58), smoothstep(.35,.95,ton));
    return mix(c, gris(c)*vec3(.95,1.0,.72), .45)*.80;
  }
  if (genre < 3.5) {          // fougères et buissons : par = 0 plante roussie
    vec3 vert = vc * mix(vec3(.66,.70,.46), vec3(1.22,.88,.36), smoothstep(.18,.62,ton));
    vert = mix(vert, gris(vert)*vec3(1.28,1.02,.42), .62);
    vec3 roux = gris(vc) * mix(vec3(2.6,1.05,.22), vec3(3.0,2.0,.30), smoothstep(.3,.7,ton));
    vec3 c = mix(roux, vert, par);
    return mix(c, gris(vc)*vec3(1.55,.86,.40), smoothstep(.50,.62,ton));
  }
  if (genre < 4.5) {          // herbe
    vec3 k = mix(vec3(.82,.76,.52), vec3(1.18,.92,.60), smoothstep(.34,.66, bn(wp*.00115)*.6+bn(wp*.0067+3.)*.4));
    k = mix(k, vec3(.82,.55,.40), smoothstep(.52,.72, bn(wp*.0031+9.)*.65+bn(wp*.022)*.35));
    return vc * k * (.72+.55*ton) * (.80+.40*bn(wp*.011+5.)) * vec3(1.75,1.50,1.0);
  }
  if (genre < 5.5) {          // arbres lointains
    float t = ton + (vc.r-.5)*.22;
    vec3 c = par > .5 ? vec3(.022,.042,.026)*(.8+.6*ton) : pal(t);
    if (par > 1.5) c = vec3(.118,.092,.078)*(.7+.6*ton);
    c *= .87+.26*fract(ton*9.7);
    c = max(mix(vec3(gris(c)), c, 1.14), 0.)*.72;
    c *= mix(.66,1.16, bn(wp*.000052+19.)*.6+bn(wp*.00018+8.)*.4);
    c *= mix(.30, 1.12, clamp(vc.g*1.15,0.,1.));
    c *= mix(.76,1.26, bn(wp*.012+monde.y*1.7)*.6+bn(wp*.043-monde.y*3.7)*.4);
    return mix(c, vec3(.035,.028,.022), vc.b);
  }
  // feuilles mortes
  return mix(vc, vc*vec3(.38,.30,.25), smoothstep(.42,.72, bn(wp*.55))*.75);
}
`;

function patche(mat, csm, cle, fn) {
  if (csm) csm.setupMaterial(mat);
  const avant = mat.onBeforeCompile;
  mat.onBeforeCompile = (s, r) => {
    if (csm) avant.call(mat, s, r);
    s.uniforms.uTemps = U.temps; s.uniforms.uSoleil = U.soleil; s.uniforms.uCouleurSoleil = U.couleurSoleil; s.uniforms.uOeil = U.oeil;
    fn(s);
  };
  mat.customProgramCacheKey = () => cle;
  return mat;
}

// passage d'un niveau de détail à l'autre : les deux sont dessinés, chacun sur sa part des points d'une trame
const FONDU = `
  { float d_ = length(instanceMatrix[3].xz - uOeil.xz);
    vFondu = vec2(clamp((d_-bande.x)/max(bande.y-bande.x,.001),0.,1.), clamp((d_-bande.z)/max(bande.w-bande.z,.001),0.,1.)); }
  if (vFondu.x <= 0.0 || vFondu.y >= 1.0) gl_Position = vec4(2.,2.,2.,1.);
`;
const COUPE = `
  { float h_ = fract(52.9829189*fract(dot(gl_FragCoord.xy, vec2(.06711056,.00583715)))); if (h_ >= vFondu.x || h_ < vFondu.y) discard; }
`;

const SOMMET = `
attribute vec4 bande;
uniform vec3 uOeil;
varying vec2 vFondu;
attribute vec4 cg;
attribute vec4 par;
attribute float ton;
uniform float uTemps;
varying vec3 vCg;
varying float vGenre, vPar, vCouche, vTon;
varying vec2 vUvm;
varying vec3 vMonde;
varying vec3 vNm;
`;
const SOMMET_CORPS = `
  vec4 pm = vec4(transformed, 1.0);
  vec3 nm = objectNormal;
  float genre_ = floor(cg.a*255.0+.5);
  #ifdef USE_INSTANCING
    pm = instanceMatrix * pm;
    nm = mat3(instanceMatrix) * nm;
  #endif
  pm = modelMatrix * pm;
  vCg = cg.rgb*cg.rgb*4.0;
  vGenre = genre_;
  vPar = floor(par.x*255.0+.5);
  if (genre_ == 3.0) vPar = par.x;
  vCouche = floor(par.y*255.0+.5);
  vTon = ton;
  vUvm = uv;
  vMonde = pm.xyz;
  vNm = normalize(mat3(modelMatrix)*nm);
`;
const VENT = `
  if (genre_ >= 1.0 && genre_ <= 4.0) {
    float ph = pm.x*.21 + pm.z*.17 - uTemps*1.1;
    float raf = .5+.5*sin(ph)*sin(ph*.41+1.3);
    float amp = (genre_ == 4.0 || genre_ == 3.0) ? .06*clamp(position.y*2.5,0.,1.) : .05*clamp(position.y/12.,0.,1.);
    vec3 b = vec3(sin(uTemps*1.7+pm.x*.9+pm.y*.7), sin(uTemps*2.3+pm.z*1.3)*.4, cos(uTemps*1.5+pm.z*.8+pm.y*.6));
    mat3 inv = transpose(mat3(instanceMatrix));
    transformed += inv * b * amp * (.35+raf) / max(dot(instanceMatrix[0].xyz, instanceMatrix[0].xyz), .01);
  }
`;

function sommet(s) {
  s.vertexShader = s.vertexShader
    .replace('#include <common>', '#include <common>\n' + SOMMET)
    .replace('#include <begin_vertex>', '#include <begin_vertex>\n  { float g0 = floor(cg.a*255.0+.5); float genre_ = g0; vec4 pm = modelMatrix*instanceMatrix*vec4(transformed,1.0);\n' + VENT + '}')
    .replace('#include <fog_vertex>', '#include <fog_vertex>\n' + SOMMET_CORPS + FONDU);
  s.fragmentShader = s.fragmentShader.replace('#include <clipping_planes_fragment>', '#include <clipping_planes_fragment>\n' + COUPE)
    .replace('#include <common>', '#include <common>\nvarying vec2 vFondu;');
}

// lumière qui traverse les feuilles et remplit les couronnes (au lieu d'un noir de plastique à contre-jour)
const TRAVERSE = `
  if (vGenre >= 1.0 && vGenre <= 4.0) {
    vec3 vue = normalize(vMonde - cameraPosition);
    float contre = pow(max(dot(vue, uSoleil), 0.0), 3.0);
    totalEmissiveRadiance += diffuseColor.rgb * uCouleurSoleil * (vGenre == 4.0 ? 0.55 + 0.9*contre : (vGenre == 2.0 && vPar > .5) ? 0.10 + 0.45*contre : 0.24 + 0.90*contre);
  }
`;

export function solide(csm) {
  const mat = new THREE.MeshStandardMaterial({ side: THREE.DoubleSide, roughness: 0.88, metalness: 0 });
  return patche(mat, csm, 'solide', (s) => {
    s.uniforms.tTex = U.textures; s.uniforms.tNorm = U.normales;
    sommet(s);
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', `#include <common>
        precision highp sampler2DArray;
        uniform sampler2DArray tTex, tNorm; uniform vec3 uSoleil, uCouleurSoleil;
        varying vec3 vCg; varying float vGenre, vPar, vCouche, vTon; varying vec2 vUvm; varying vec3 vMonde; varying vec3 vNm;
        ${BRUIT}\n${TEINTES}`)
      .replace('#include <map_fragment>', `
        vec3 tex_ = vCouche < 254.5 ? texture(tTex, vec3(vUvm, floor(vCouche+.5))).rgb : vec3(1.0);
        vec3 c;
        if (vGenre < 0.5) {
          c = vCg * tex_;
          float mousse = vPar/255.0;
          if (mousse > 0.0) {
            vec2 p = vMonde.xz*100.0 + vMonde.y*70.0;
            float k = clamp(smoothstep(.58,.98, vNm.y + (bn(p*.021)-.5)*.9 + (bn(p*.09)-.5)*.5)*mousse*1.2, 0., 1.) * smoothstep(.36,.62, bn(p*.006+3.)+mousse*.25);
            c = mix(c, vec3(.075,.074,.028)*(.6+.8*bn(p*.4)), k*.85);
          }
        } else if (vGenre < 6.5) {
          vec3 base = (vGenre > 1.5 && vGenre < 3.5) ? vCg*tex_ : vCg;
          c = teinteGenre(vGenre, base, vPar, vTon, vMonde);
        } else c = vCg;
        diffuseColor.rgb = c;
      `)
      .replace('#include <normal_fragment_begin>', `#include <normal_fragment_begin>
        if (vGenre > 0.5 && vGenre < 6.5) { normal = normalize(vNormal); nonPerturbedNormal = normal; }
        // l'herbe est éclairée comme le sol qu'elle couvre
        if (vGenre > 3.5 && vGenre < 4.5) { normal = normalize(mix(normal, (viewMatrix*vec4(0.,1.,0.,0.)).xyz, .8)); nonPerturbedNormal = normal; }
        // relief de la pierre, des écorces, des planches : repère tiré des dérivées (pas de tangentes dans les modèles)
        if (vGenre < 0.5 && vCouche < 254.5) {
          vec3 q0 = dFdx(-vViewPosition), q1 = dFdy(-vViewPosition); vec2 s0 = dFdx(vUvm), s1 = dFdy(vUvm);
          vec3 p1 = cross(q1, normal), p0 = cross(normal, q0);
          vec3 T_ = p1*s0.x + p0*s1.x, B_ = p1*s0.y + p0*s1.y;
          float det = max(dot(T_,T_), dot(B_,B_));
          if (det > 0.0) {
            vec3 nm_ = texture(tNorm, vec3(vUvm, floor(vCouche+.5))).xyz*2.0 - 1.0;
            float inv = inversesqrt(det);
            normal = normalize(T_*(nm_.x*inv*1.5) + B_*(nm_.y*inv*1.5) + normal*max(nm_.z, .2));
          }
        }`)
      .replace('#include <roughnessmap_fragment>', `float roughnessFactor = vGenre > 7.5 ? 0.08 : roughness;`)
      .replace('#include <emissivemap_fragment>', `
        if (vGenre > 6.5 && vGenre < 7.5) totalEmissiveRadiance += vCg * 6.0;
        ${TRAVERSE}`);
  });
}

export function cartes(csm, atlas) {
  const mat = new THREE.MeshStandardMaterial({ side: THREE.DoubleSide, roughness: 0.85, metalness: 0, map: atlas, alphaTest: 0.5 });
  mat.alphaToCoverage = true;
  return patche(mat, csm, 'cartes', (s) => {
    sommet(s);
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', `#include <common>
        uniform vec3 uSoleil, uCouleurSoleil;
        varying vec3 vCg; varying float vGenre, vPar, vCouche, vTon; varying vec2 vUvm; varying vec3 vMonde; varying vec3 vNm;
        ${BRUIT}\n${TEINTES}`)
      .replace('#include <map_fragment>', `
        vec4 carte = texture2D(map, vMapUv);
        diffuseColor.a = carte.a;
        // une carte vue par la tranche disparaît au lieu de faire un trait
        vec3 face = normalize(cross(dFdx(vMonde), dFdy(vMonde)));
        if (abs(dot(face, normalize(cameraPosition - vMonde))) < 0.11) discard;
        // chaque feuille a sa nuance (vert de l'atlas) et son relief (rouge)
        float feuille = carte.g - .5;
        float ton_ = vGenre < 1.5 ? vTon + feuille*.22 : vTon;
        diffuseColor.rgb = teinteGenre(vGenre, vCg, vPar, ton_, vMonde) * max(0.05, 1.0 + (carte.r-.62)*2.1) * (1.0 + feuille*.35);
      `)
      .replace('#include <normal_fragment_begin>', `#include <normal_fragment_begin>
        normal = normalize(vNormal); nonPerturbedNormal = normal;`)
      .replace('#include <emissivemap_fragment>', TRAVERSE);
  });
}

// ------------------------------------------------------------------ le sol
export function sol(csm, g) {
  const mat = new THREE.MeshStandardMaterial({ roughness: 0.95, metalness: 0 });
  const trou = g.trou || [1, 1, -1, -1];
  return patche(mat, csm, 'sol', (s) => {
    Object.assign(s.uniforms, {
      tSol: U.couchesSol, tSolN: U.normalesSol, tMasques: { value: g.texMasques }, tModif: { value: g.texModif }, uSurligne: U.surligne,
      uGrille: { value: new THREE.Vector4(g.x0, g.y0, 1 / (g.pas * (g.nx - 1)), 1 / (g.pas * (g.ny - 1))) }, uTaille: { value: new THREE.Vector2(g.nx, g.ny) },
      uTrou: { value: new THREE.Vector4(...trou) }, uAltitudes: { value: new THREE.Vector2(g.resineux, g.denude) },
      uBas: { value: (g.regles && g.regles.bas || 0) * 100 }, uTeintePre: { value: new THREE.Vector3(...(g.regles && g.regles.pre || [1.32, 1.14, .82])) },
      uFrais: { value: g.regles && g.regles.frais || 0 },
    });
    s.vertexShader = s.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vMonde; varying vec3 vNm;')
      .replace('#include <fog_vertex>', '#include <fog_vertex>\n vMonde = (modelMatrix*vec4(transformed,1.0)).xyz; vNm = normalize(mat3(modelMatrix)*objectNormal);');
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', `#include <common>
        precision highp sampler2DArray;
        uniform sampler2DArray tSol, tSolN; uniform sampler2D tMasques, tModif; uniform float uSurligne;
        uniform vec4 uGrille, uTrou; uniform vec2 uAltitudes, uTaille; uniform float uBas, uFrais; uniform vec3 uTeintePre;
        varying vec3 vMonde; varying vec3 vNm;
        ${BRUIT}
        float rugSol = .93;
        vec3 normaleSol;`)
      .replace('#include <map_fragment>', `
        vec3 W = vMonde;
        vec2 plan = vec2(W.x, -W.z);
        if (plan.x > uTrou.x && plan.x < uTrou.z && plan.y > uTrou.y && plan.y < uTrou.w) discard;
        vec2 wp = W.xz*100.0;
        float d = length(cameraPosition - W);
        vec2 guv = ((plan - uGrille.xy) * uGrille.zw * (uTaille - 1.0) + 0.5) / uTaille;
        vec4 M = texture2D(tMasques, guv);
        vec3 N = normalize(vNm);
        float H = W.y*100.0;
        vec4 n = vec4(bn(wp*.0007)*.6+bn(wp*.0041)*.4, bn(wp*.0119+7.)*.6+bn(wp*.057)*.4, bn(wp*.0023+31.)*.6+bn(wp*.017)*.4, bn(wp*.19+3.));
        vec2 uv = vec2(wp.x, -wp.y);
        #define T(k, e) texture(tSol, vec3(uv/(e), float(k))).rgb
        // litière de feuilles, humus, mousse
        vec3 litiere = T(0, 230.) * mix(vec3(.72,.60,.50), vec3(1.05,.90,.70), n.r);
        vec2 uvt = vec2(wp.x*.7986 - wp.y*.6018, -wp.x*.6018 - wp.y*.7986)/367.0 + .37;
        litiere = mix(litiere, texture(tSol, vec3(uvt, 0.)).rgb*mix(vec3(.72,.60,.50), vec3(1.05,.90,.70), n.r), smoothstep(.40,.60, bn(wp*.0057+61.)*.65+bn(wp*.019+7.)*.35));
        litiere = mix(litiere, litiere*vec3(.74,.66,.60), smoothstep(.40,.62,n.b));
        litiere = mix(litiere, litiere*vec3(.45,.42,.40), smoothstep(.54,.74, bn(wp*.0085+41.)*.6+bn(wp*.031)*.4)*.85);
        litiere = mix(vec3(gris(litiere)), litiere, .82);
        vec3 mousse = T(5, 170.) * vec3(.46,.50,.24);
        litiere = mix(litiere, mousse, smoothstep(.62,.80,n.g) * smoothstep(.40,.65,n.r) * .55);
        // le pré
        vec3 pre = mix(T(1, 420.), T(6, 290.), smoothstep(.42,.70,n.a)*.7);
        pre = mix(vec3(gris(pre)), pre, .60);
        float ta = bn(wp*.00115)*.6+bn(wp*.0067+3.)*.4, tb = bn(wp*.0031+9.)*.65+bn(wp*.022)*.35;
        vec3 tc = mix(vec3(.72,.76,.46), vec3(1.22,1.00,.62), smoothstep(.34,.66,ta));
        tc = mix(tc, vec3(.82,.56,.38), smoothstep(.52,.72,tb));
        tc = mix(tc, vec3(.62,.80,.40)*(.85+.3*tb), uFrais);          // un pré vert, sans les plaques rousses de l'automne
        pre *= tc*(.80+.40*bn(wp*.011+5.))*uTeintePre;
        vec3 terre = T(2, 330.) * vec3(.42,.34,.27);
        pre = mix(pre, terre, smoothstep(.62,.80, bn(wp*.0042+17.)*.6+bn(wp*.019)*.4));
        vec3 sentier = T(2, 260.) * mix(vec3(.37,.30,.23), vec3(.54,.45,.35), n.g);
        sentier = mix(sentier, T(7, 210.)*vec3(.42,.37,.31), smoothstep(.48,.72,n.a)*.65);
        sentier = mix(sentier, litiere*.92, smoothstep(.56,.70, bn(wp*.013+23.)*.55+bn(wp*.047)*.45) + (1.0-smoothstep(.55,.95,M.r))*.6);
        vec3 galets = mix(T(7, 240.), T(3, 190.)*vec3(.80,.78,.72), smoothstep(.45,.66,n.g))*vec3(.56,.47,.36);
        // le rocher, projeté sur les trois plans
        float pente = sqrt(clamp(1.0-N.y*N.y, 0., 1.))/max(N.y,.05);
        float roc = smoothstep(.66,1.02, pente + (bn(wp*.0031)-.5)*.55 + (bn(wp*.017)-.5)*.25);
        roc = max(roc, M.a*step(.45, pente));
        vec3 couleurRoc = vec3(0.);
        vec3 w3 = pow(abs(N)+.001, vec3(5.)); w3 /= w3.x+w3.y+w3.z;
        if (roc > .001) {
          float gauchi = (bn((wp+W.y*37.)*.0016)-.5)*110.0 + (bn((wp+W.y*37.)*.0071+5.)-.5)*55.0;
          vec2 ux = vec2(wp.y, H+gauchi), uz = vec2(wp.x, H+gauchi);
          couleurRoc = T(4, 620.)*w3.y + texture(tSol, vec3(ux/620., 4.)).rgb*w3.x + texture(tSol, vec3(uz/620., 4.)).rgb*w3.z;
          couleurRoc *= vec3(.55,.50,.43);
          couleurRoc = mix(couleurRoc, couleurRoc*vec3(1.32,1.38,1.24), smoothstep(.40,.66, bn(wp*.0019+H*.0033)*.65+bn(vec2(wp.x,H)*.0067)*.35));
          float z = H + (bn(wp*.0041)-.5)*130.0 + (bn(wp*.019)-.5)*30.0;
          float banc = bn(vec2(z*.021, 3.0))*.6+bn(vec2(z*.067, 9.0))*.4;
          vec2 q = vec2(wp.x+wp.y, H*2.3)*.012; float f = abs(bn(q+bn(q*2.1))-.5);
          couleurRoc *= (.76+.48*banc)*mix(.55,1.0,smoothstep(.0,.055,f));
          vec3 mr = mix(vec3(.030,.040,.014), vec3(.085,.070,.024), bn(wp*.0071+3.))*(.35+1.3*(bn(wp*.028)*.45+bn(wp*.11)*.55));
          couleurRoc = mix(couleurRoc, mr, smoothstep(.50,.74, bn(wp*.0023+H*.0041+7.)*.65+bn(vec2(wp.x,H)*.009)*.35 + w3.y*.16));
        }
        float sen = smoothstep(.25,.65, M.r+(bn(wp*.021)-.5)*.35);
        float prem = smoothstep(.30,.70, M.g+(bn(wp*.008)-.5)*.45);
        float hum = smoothstep(.25,.75, M.b+(bn(wp*.013)-.5)*.4);
        float galet = max(hum*(1.0-smoothstep(.42,.70, pente+(bn(wp*.009+2.)-.5)*.5)), smoothstep(30.0,-40.0,H-uBas));
        vec3 c = mix(litiere, pre, prem);
        c = mix(c, mousse*.75, smoothstep(.2,.6,M.b)*.40);
        c = mix(c, galets, galet);
        c = mix(c, sentier, sen);
        c = mix(c, couleurRoc, roc);
        float mouille = clamp(smoothstep(60.,0.,H-uBas)*smoothstep(.1,.4,M.b) + smoothstep(.35,.8,M.b)*.45, 0., 1.);
        c *= mix(1.0, .52, mouille);
        // au loin : le couvert des arbres, en couronnes de toutes les couleurs
        float loin = smoothstep(300.0, 620.0, d) * (1.0 - roc*(1.0-.85*smoothstep(400.0,1100.0,d))) * (1.0-smoothstep(.2,.5,prem)) * step(60.0, H);
        vec2 gr = vec2(0.);
        if (loin > 0.0) {
          vec2 q = wp/900.0 + vec2(bn(wp*.0019), bn(wp*.0019+9.))*.7; vec2 ic = floor(q), fc = fract(q);
          float best = 9.0; vec2 bc = vec2(0.), bv = vec2(0.);
          for (int y=-1; y<=1; y++) for (int x=-1; x<=1; x++) { vec2 o = vec2(x,y); vec2 cc = o+hh2(ic+o)*.8+.1-fc; float dd = dot(cc,cc); if (dd<best) { best=dd; bc=ic+o; bv=cc; } }
          float nap = (bn(wp*.000085)-.5)*1.9+(bn(wp*.00023+4.)-.5)*1.1;
          float h5 = hh(bc+5.3);
          float resineux = step(.62, bn(wp*.00007+11.)*.7+bn(wp*.0003)*.3 + (H-uAltitudes.x*100.0)/90000.0 + (hh(bc)-.5)*.3);
          vec3 col = pal(.50+nap*1.15+(h5-.5)*.24);
          col = mix(col, vec3(.022,.045,.022), resineux);
          float creux = smoothstep(.95,.15,best);
          col *= mix(.48,1.05,creux)*(.90+.20*hh(bc+2.7));
          col *= mix(.66,1.16, bn(wp*.000052+19.)*.6+bn(wp*.00018+8.)*.4);
          float nu = smoothstep(.44,.64, bn(wp*.00019+23.)*.6+bn(wp*.0011+2.)*.4 + (H-uAltitudes.y*100.0)/60000.0);
          col = mix(col, vec3(.092,.066,.052)*(.55+.9*hh(bc+9.1))*mix(.5,1.1,creux), nu*(1.0-resineux)*.85);
          col = max(mix(vec3(gris(col)), col, 1.14), 0.)*.72;
          c = mix(c, col, loin);
          gr = bv*loin;
        }
        c *= mix(1.0, .55, nuage(wp)*smoothstep(250.0, 600.0, d));
        diffuseColor.rgb = c;
        rugSol = mix(mix(mix(.93,.70,roc), .30, mouille), .97, loin);
        // relief fin : cartes de normales des couches, fondues avec la distance
        float fin = 1.0 - smoothstep(30.0, 90.0, d);
        vec3 no = N;
        if (fin > 0.0 && roc < .99) {
          vec3 nl = texture(tSolN, vec3(uv/230., 0.)).xyz*2.-1.;
          vec3 np = texture(tSolN, vec3(uv/420., 1.)).xyz*2.-1.;
          vec3 ns = texture(tSolN, vec3(uv/260., 2.)).xyz*2.-1.;
          vec3 t_ = mix(mix(nl, np, prem), ns, sen);
          no = normalize(N + vec3(t_.x, 0., t_.y)*.9*fin*(1.0-roc));
        }
        if (roc > 0.01) {
          vec3 rx = texture(tSolN, vec3(vec2(wp.y,H)/620., 4.)).xyz*2.-1., rz = texture(tSolN, vec3(vec2(wp.x,H)/620., 4.)).xyz*2.-1.;
          vec3 per = vec3(rz.x*w3.z, -(rx.y*w3.x+rz.y*w3.z), rx.x*w3.x);
          no = normalize(mix(no, normalize(N + per*1.6), roc*(1.0-smoothstep(150.0,500.0,d))));
        }
        normaleSol = normalize(no + vec3(-gr.x, 0., -gr.y)*.9);
        float modif = texture2D(tModif, guv).r;
      `)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = rugSol;')
      .replace('#include <normal_fragment_maps>', 'normal = normalize((viewMatrix*vec4(normaleSol, 0.0)).xyz);')
      .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += vec3(1.6, 0.05, 0.9) * modif * uSurligne;');
  });
}
