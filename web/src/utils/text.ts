/** Lowercase, without accents: what we compare when someone types. */
export const plain = (text: string) =>
  text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/’/g, "'")

/** Accepts "5.7" and "5,7". Returns null while the field is empty or unfinished. */
export const readNumber = (text: string) => {
  const value = Number(text.trim().replace(',', '.'))
  return text.trim() === '' || !Number.isFinite(value) ? null : value
}

/** Units without the UCUM code decorations: "mm[Hg]" becomes "mmHg". */
export const readableUnit = (unit: string | null) =>
  (unit ?? '')
    .replace(/^\{(score|T-score|nominal|count|#)\}$/, '')
    .replace(/\{1\.73_m2\}/, '1.73 m²')
    .replace('10*3', '10³')
    .replace('10*6', '10⁶')
    .replace('kg/m2', 'kg/m²')
    .replace(/^Cel$/, '°C')
    .replace(/[[\]{}]/g, '')
