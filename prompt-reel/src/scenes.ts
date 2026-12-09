// Сахна картасы: әр сөйлем = бір промпт. w — сөз индексі (words.json), уақыт сол сөзден алынады.
export type Card = {w: number; t: string; icon?: 'spark' | 'check' | 'x' | 'money' | 'users' | 'target' | 'calendar'; side?: 'left' | 'right' | 'top'};
export type Kin = {w: number; lines: {t: string; w: number; accent?: boolean}[]};
export type Sentence = {
  from: number; to: number;           // сөз индекстері (қоса алғанда)
  layout: 'head' | 'split' | 'full' | 'cta';
  zoom?: 1 | 1.2;
  cards?: Card[];
  kin?: Kin;                            // ортада кинетик мәтін (толық экран), w-дан бастап
};

export const SENTENCES: Sentence[] = [
  {from: 0, to: 11, layout: 'head', cards: [{w: 0, t: 'Қытай медицинасы орталығы', icon: 'spark', side: 'top'}],
    kin: {w: 8, lines: [{t: '18 млн теңге', w: 8, accent: true}, {t: 'продажа', w: 10}]}},
  {from: 12, to: 17, layout: 'head', zoom: 1.2, cards: [
    {w: 13, t: '2079 $ жарнама', icon: 'money', side: 'left'},
    {w: 16, t: '938 лид', icon: 'users', side: 'right'}]},
  {from: 18, to: 22, layout: 'head'},
  {from: 23, to: 29, layout: 'head', zoom: 1.2, kin: {w: 27, lines: [{t: 'үнсіз', w: 27, accent: true}, {t: 'отыра береді', w: 28}]}},
  {from: 30, to: 35, layout: 'head', cards: [
    {w: 31, t: 'Күнделікті отчет', icon: 'x', side: 'top'},
    {w: 33, t: 'Кері байланыс', icon: 'x', side: 'top'},
    {w: 34, t: 'Лид', icon: 'x', side: 'top'}]},
  {from: 36, to: 42, layout: 'head', zoom: 1.2, cards: [{w: 41, t: 'Записьтер бос', icon: 'calendar', side: 'top'}]},
  {from: 43, to: 50, layout: 'head', kin: {w: 45, lines: [{t: 'ақша кетіп жатыр', w: 45}, {t: 'табыс жоқ', w: 50, accent: true}]}},
  {from: 51, to: 52, layout: 'full', kin: {w: 51, lines: [{t: 'Ал мен', w: 51}, {t: 'не істедім?', w: 52, accent: true}]}},
  {from: 53, to: 58, layout: 'split', cards: [
    {w: 56, t: 'Мақсатты аудитория', icon: 'target', side: 'top'},
    {w: 58, t: 'зерттедім', icon: 'check', side: 'top'}]},
  {from: 59, to: 62, layout: 'head', cards: [
    {w: 60, t: 'не мазалайды?', icon: 'spark', side: 'left'},
    {w: 61, t: 'неден қорқады?', icon: 'spark', side: 'right'}]},
  {from: 63, to: 72, layout: 'head', zoom: 1.2, kin: {w: 69, lines: [{t: 'мақсатты', w: 69}, {t: 'лидтер', w: 70, accent: true}]}},
  {from: 73, to: 77, layout: 'head', cards: [{w: 75, t: 'Записьтер толды', icon: 'calendar', side: 'top'}]},
  {from: 78, to: 86, layout: 'head', zoom: 1.2, cards: [{w: 81, t: 'нақты нәтиже', icon: 'check', side: 'top'}]},
  {from: 87, to: 93, layout: 'cta'},
];
