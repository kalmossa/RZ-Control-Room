/**
 * La démo existe en deux langues : la même interface, construite deux fois (DEMO_LANG=en pour l'anglais).
 *
 * Les deux textes se suivent dans le code : on ne peut pas en changer un sans voir l'autre. Ce qui n'existe que dans
 * l'application, au travail, reste en français.
 */
declare const __LANG__: 'fr' | 'en';

export const english = __LANG__ === 'en';
export const t = (fr: string, en: string) => (english ? en : fr);
export const locale = t('fr-FR', 'en-GB');
