/**
 * Scripted responder for the public demo build (NEXT_PUBLIC_DEMO_MODE=1).
 *
 * The demo never talks to a server: every answer below is written in advance
 * and matched against the suggested sample questions. Nothing here may name a
 * real company, customer, supplier or product.
 */

export type DemoLocale = "fa" | "en";

export type DemoSource = { title: string; note: string };

export type DemoProduct = { title: string; subtitle: string };

export type DemoAnswer = {
  /** Sample id, or "fallback" for a free-typed question. */
  id: string;
  content: string;
  sources: DemoSource[];
  product?: DemoProduct;
};

type Localized<T> = Record<DemoLocale, T>;

type DemoSample = {
  id: string;
  question: Localized<string>;
  answer: Localized<string>;
  sources: Localized<DemoSource[]>;
  product?: Localized<DemoProduct>;
};

export const DEMO_SAMPLES: DemoSample[] = [
  {
    id: "sulfur-d5453",
    question: {
      fa: "برای اندازه‌گیری گوگرد در گازوئیل طبق ASTM D5453 چه دستگاهی پیشنهاد می‌کنید؟",
      en: "Which instrument do you recommend for measuring sulfur in diesel per ASTM D5453?",
    },
    answer: {
      fa: `## پیشنهاد: آنالایزر گوگرد به روش فلورسانس فرابنفش (UVF)

استاندارد **ASTM D5453** برای اندازه‌گیری گوگرد کل در سوخت‌های سبک مثل گازوئیل از روش **احتراق و فلورسانس فرابنفش (UVF)** استفاده می‌کند [1]. نمونه در کوره‌ای با دمای حدود ۱۰۰۰ درجه سوزانده می‌شود، گوگرد به SO₂ تبدیل و با تابش UV برانگیخته می‌شود و شدت فلورسانس آن متناسب با مقدار گوگرد است.

### مشخصات کلیدی دستگاه مناسب

| ویژگی | مقدار |
| --- | --- |
| روش اندازه‌گیری | UVF (فلورسانس فرابنفش) |
| گسترهٔ اندازه‌گیری | ۰٫۵ تا ۱۰٬۰۰۰ ppm |
| زمان هر آنالیز | حدود ۵ دقیقه |
| تکرارپذیری | بهتر از ۲٪ |

### نکته‌های انتخاب

- برای گازوئیل‌های کم‌گوگرد (مثل یورو ۵ با حد ۱۰ ppm)، حد تشخیص پایین و **نمونه‌گیر خودکار** اهمیت زیادی دارد [2].
- کالیبراسیون را با استانداردهای گوگرد در ماتریس مشابه نمونه (مثلاً دی‌بوتیل‌سولفید در ایزواکتان) انجام دهید.
- اگر نمونه‌های سنگین‌تر هم دارید، دستگاهی با ماژول تزریق جامد/مایع ویسکوز در نظر بگیرید.

> این پاسخ نمونه است و در نسخهٔ نمایشی از پیش نوشته شده است.`,
      en: `## Recommendation: an ultraviolet fluorescence (UVF) sulfur analyzer

**ASTM D5453** measures total sulfur in light fuels such as diesel by **combustion and ultraviolet fluorescence (UVF)** [1]. The sample is burned in a furnace at about 1000 °C, sulfur is converted to SO₂, the SO₂ is excited with UV light, and its fluorescence is proportional to the sulfur content.

### Key specifications to look for

| Feature | Value |
| --- | --- |
| Method | UVF (ultraviolet fluorescence) |
| Measuring range | 0.5 – 10,000 ppm |
| Time per analysis | about 5 minutes |
| Repeatability | better than 2% |

### Selection tips

- For ultra-low-sulfur diesel (e.g. Euro 5, 10 ppm limit), a low detection limit and an **autosampler** matter most [2].
- Calibrate with sulfur standards in a matrix similar to your samples (e.g. dibutyl sulfide in isooctane).
- If you also run heavier samples, consider an instrument with a solids / viscous-liquid inlet.

> This is a sample answer, written in advance for the demo.`,
    },
    sources: {
      fa: [
        { title: "ASTM D5453 — گوگرد کل در هیدروکربن‌های سبک به روش UVF", note: "استاندارد روش آزمون" },
        { title: "راهنمای انتخاب آنالایزر گوگرد (سند نمونه)", note: "بانک دانش نمایشی" },
      ],
      en: [
        { title: "ASTM D5453 — Total sulfur in light hydrocarbons by UVF", note: "Test method standard" },
        { title: "Sulfur analyzer selection guide (sample document)", note: "Demo knowledge base" },
      ],
    },
    product: {
      fa: { title: "Sulfur Analyzer", subtitle: "آنالایزر گوگرد UVF · ۰٫۵ تا ۱۰٬۰۰۰ ppm · نمونه‌گیر خودکار" },
      en: { title: "Sulfur Analyzer", subtitle: "UVF sulfur analyzer · 0.5 – 10,000 ppm · autosampler" },
    },
  },
  {
    id: "xrf-vs-icp",
    question: {
      fa: "تفاوت XRF و ICP-OES برای آنالیز عناصر در کاتالیست چیست؟",
      en: "What is the difference between XRF and ICP-OES for elemental analysis of catalysts?",
    },
    answer: {
      fa: `## مقایسهٔ XRF و ICP-OES برای کاتالیست‌ها

هر دو روش عناصر را اندازه می‌گیرند، اما در آماده‌سازی نمونه و حد تشخیص تفاوت زیادی دارند [1].

| معیار | XRF | ICP-OES |
| --- | --- | --- |
| آماده‌سازی نمونه | پرس قرص یا ذوب (Fused bead) | هضم اسیدی کامل |
| حد تشخیص | معمولاً ppm تا درصد | ppb تا ppm |
| سرعت | سریع، چند دقیقه | کندتر به‌خاطر هضم |
| مخرب بودن | غیرمخرب | مخرب |
| مناسب برای | عناصر اصلی (Al، Si، Mo، Ni) | عناصر جزئی و فلزات گران‌بها (Pt، Pd) |

### جمع‌بندی

- برای **کنترل کیفیت روزانه** و عناصر اصلی، XRF سریع‌تر و کم‌هزینه‌تر است.
- برای **فلزات گران‌بها در غلظت پایین** یا آلاینده‌های جزئی، ICP-OES دقیق‌تر است [2].
- بسیاری از آزمایشگاه‌ها از هر دو استفاده می‌کنند: XRF برای غربالگری و ICP برای تأیید.`,
      en: `## XRF vs ICP-OES for catalysts

Both measure elements, but they differ a lot in sample preparation and detection limits [1].

| Criterion | XRF | ICP-OES |
| --- | --- | --- |
| Sample prep | Pressed pellet or fused bead | Full acid digestion |
| Detection limit | Typically ppm to % | ppb to ppm |
| Speed | Fast, a few minutes | Slower because of digestion |
| Destructive | No | Yes |
| Best for | Major elements (Al, Si, Mo, Ni) | Trace elements and precious metals (Pt, Pd) |

### Summary

- For **routine QC** and major elements, XRF is faster and cheaper.
- For **precious metals at low levels** or trace contaminants, ICP-OES is more accurate [2].
- Many labs use both: XRF for screening and ICP for confirmation.`,
    },
    sources: {
      fa: [
        { title: "مروری بر روش‌های آنالیز عنصری کاتالیست (سند نمونه)", note: "بانک دانش نمایشی" },
        { title: "ASTM D7260 — بهینه‌سازی ICP-OES برای فرآورده‌های نفتی", note: "استاندارد روش آزمون" },
      ],
      en: [
        { title: "Overview of elemental analysis methods for catalysts (sample document)", note: "Demo knowledge base" },
        { title: "ASTM D7260 — Optimizing ICP-OES for petroleum products", note: "Test method standard" },
      ],
    },
  },
  {
    id: "tan-d664",
    question: {
      fa: "عدد اسیدی (TAN) روغن را با چه روشی اندازه بگیرم؟",
      en: "How should I measure the total acid number (TAN) of an oil?",
    },
    answer: {
      fa: `## اندازه‌گیری عدد اسیدی کل (TAN)

روش مرجع، **تیتراسیون پتانسیومتری طبق ASTM D664** است [1]. نمونه در مخلوط تولوئن، ایزوپروپانول و کمی آب حل می‌شود و با محلول الکلی KOH تا نقطهٔ عطف منحنی پتانسیل تیتر می‌شود.

### مراحل کلی

1. توزین نمونه متناسب با TAN مورد انتظار (برای روغن نو معمولاً ۵ تا ۲۰ گرم).
2. افزودن حلال تیتراسیون و هم‌زدن تا انحلال کامل.
3. تیتر با KOH ۰٫۱ مولار الکلی با الکترود ترکیبی مناسب محیط غیرآبی.
4. انجام آزمون شاهد (Blank) و محاسبه بر حسب mg KOH/g.

### نکته‌ها

- الکترود را بین آزمون‌ها در حلال مناسب نگه دارید تا پاسخ آن کند نشود [2].
- برای روغن‌های تیره، روش رنگ‌سنجی (ASTM D974) دقت کمتری دارد و D664 ترجیح دارد.`,
      en: `## Measuring total acid number (TAN)

The reference method is **potentiometric titration per ASTM D664** [1]. The sample is dissolved in a mix of toluene, isopropanol and a little water and titrated with alcoholic KOH to the inflection point of the potential curve.

### Outline

1. Weigh a sample sized to the expected TAN (typically 5–20 g for new oil).
2. Add titration solvent and stir until fully dissolved.
3. Titrate with 0.1 M alcoholic KOH using a combined electrode suited to non-aqueous media.
4. Run a blank and report the result in mg KOH/g.

### Tips

- Keep the electrode in a suitable solvent between runs so its response does not slow down [2].
- For dark oils the colour-indicator method (ASTM D974) is less precise; D664 is preferred.`,
    },
    sources: {
      fa: [
        { title: "ASTM D664 — عدد اسیدی فرآورده‌های نفتی به روش تیتراسیون پتانسیومتری", note: "استاندارد روش آزمون" },
        { title: "نگهداری الکترود در تیتراسیون غیرآبی (سند نمونه)", note: "بانک دانش نمایشی" },
      ],
      en: [
        { title: "ASTM D664 — Acid number of petroleum products by potentiometric titration", note: "Test method standard" },
        { title: "Electrode care in non-aqueous titration (sample document)", note: "Demo knowledge base" },
      ],
    },
    product: {
      fa: { title: "Automatic Titrator", subtitle: "تیتراتور خودکار پتانسیومتری · مناسب ASTM D664" },
      en: { title: "Automatic Titrator", subtitle: "Automatic potentiometric titrator · suited to ASTM D664" },
    },
  },
  {
    id: "gc-tailing",
    question: {
      fa: "در کروماتوگرافی گازی، دلیل دم‌کشیدن پیک‌ها (Peak Tailing) چیست؟",
      en: "What causes peak tailing in gas chromatography?",
    },
    answer: {
      fa: `## علت‌های رایج دم‌کشیدن پیک در GC

دم‌کشیدن پیک معمولاً نشانهٔ **برهم‌کنش ناخواستهٔ آنالیت با سطوح فعال** یا مشکل در مسیر جریان است [1].

### بررسی به ترتیب احتمال

1. **لاینر آلوده یا فعال** — لاینر و سپتوم را تعویض کنید؛ از لاینر غیرفعال‌شده (Deactivated) استفاده کنید.
2. **برش نامناسب ستون** — ابتدای ستون را ۱۰ تا ۲۰ سانتی‌متر کوتاه کنید و برش صاف بزنید.
3. **نصب نادرست ستون** — عمق ورود ستون به انژکتور و دتکتور را طبق دستورالعمل تنظیم کنید.
4. **ترکیبات قطبی روی ستون غیرقطبی** — برای اسیدها و آمین‌ها ستون مناسب انتخاب کنید [2].
5. **دمای پایین انژکتور** — دمای انژکتور را برای تبخیر کامل نمونه بررسی کنید.

> اگر فقط پیک‌های قطبی دم دارند، مشکل از فعالیت سطحی است؛ اگر همهٔ پیک‌ها دم دارند، مسیر جریان یا نصب ستون را بررسی کنید.`,
      en: `## Common causes of peak tailing in GC

Tailing usually points to **unwanted interaction of the analyte with active surfaces** or a problem in the flow path [1].

### Check in order of likelihood

1. **Dirty or active liner** — replace the liner and septum; use a deactivated liner.
2. **Poor column cut** — trim 10–20 cm from the inlet end with a clean, square cut.
3. **Incorrect column installation** — set the insertion depth into the inlet and detector per the manual.
4. **Polar compounds on a non-polar column** — choose a suitable phase for acids and amines [2].
5. **Inlet too cool** — check that the inlet temperature fully vaporises the sample.

> If only polar peaks tail, suspect surface activity; if every peak tails, check the flow path or column installation.`,
    },
    sources: {
      fa: [
        { title: "راهنمای عیب‌یابی کروماتوگرافی گازی (سند نمونه)", note: "بانک دانش نمایشی" },
        { title: "انتخاب فاز ساکن ستون GC (سند نمونه)", note: "بانک دانش نمایشی" },
      ],
      en: [
        { title: "Gas chromatography troubleshooting guide (sample document)", note: "Demo knowledge base" },
        { title: "Choosing a GC stationary phase (sample document)", note: "Demo knowledge base" },
      ],
    },
  },
  {
    id: "water-kf",
    question: {
      fa: "برای اندازه‌گیری آب در روغن ترانسفورماتور چه روشی مناسب است؟",
      en: "Which method suits measuring water in transformer oil?",
    },
    answer: {
      fa: `## اندازه‌گیری آب در روغن ترانسفورماتور

برای مقادیر کم آب (چند ppm تا چند صد ppm)، روش مناسب **تیتراسیون کارل فیشر کولومتری** است؛ استانداردهای رایج **ASTM D1533** و **IEC 60814** هستند [1].

### چرا کولومتری؟

- حساسیت بسیار بالا برای مقادیر ppm.
- نیاز به استانداردسازی تیترانت ندارد؛ ید به‌صورت الکتریکی تولید می‌شود.
- با **آون کارل فیشر** می‌توان از تداخل افزودنی‌های روغن جلوگیری کرد [2].

### نکته‌های نمونه‌برداری

- نمونه را در ظرف شیشه‌ای خشک و دربسته بگیرید و سریع آنالیز کنید.
- دمای روغن هنگام نمونه‌برداری را ثبت کنید؛ حلالیت آب به دما وابسته است.`,
      en: `## Measuring water in transformer oil

For low water levels (a few ppm to a few hundred ppm) the right method is **coulometric Karl Fischer titration**; common standards are **ASTM D1533** and **IEC 60814** [1].

### Why coulometric?

- Very high sensitivity at ppm levels.
- No titrant standardisation; iodine is generated electrically.
- A **Karl Fischer oven** avoids interference from oil additives [2].

### Sampling tips

- Sample into a dry, sealed glass container and analyse promptly.
- Record the oil temperature at sampling; water solubility depends on temperature.`,
    },
    sources: {
      fa: [
        { title: "ASTM D1533 — آب در مایعات عایق به روش کارل فیشر کولومتری", note: "استاندارد روش آزمون" },
        { title: "استفاده از آون در کارل فیشر (سند نمونه)", note: "بانک دانش نمایشی" },
      ],
      en: [
        { title: "ASTM D1533 — Water in insulating liquids by coulometric Karl Fischer", note: "Test method standard" },
        { title: "Using an oven with Karl Fischer (sample document)", note: "Demo knowledge base" },
      ],
    },
    product: {
      fa: { title: "Karl Fischer Titrator", subtitle: "کارل فیشر کولومتری · مناسب مقادیر ppm" },
      en: { title: "Karl Fischer Titrator", subtitle: "Coulometric Karl Fischer · suited to ppm levels" },
    },
  },
];

const FALLBACK: Localized<string> = {
  fa: `این یک **نسخهٔ نمایشی** است و فقط به سؤال‌های نمونه پاسخ می‌دهد؛ پرسش آزاد به هوش مصنوعی فرستاده نمی‌شود.

لطفاً یکی از سؤال‌های پیشنهادی زیر را انتخاب کنید تا نمونه‌ای از پاسخ‌های دستیار را ببینید. در نسخهٔ واقعی، دستیار با بانک دانش شرکت، استانداردها و کاتالوگ محصولات به هر پرسش فنی پاسخ می‌دهد.`,
  en: `This is a **demo** and only answers the sample questions; free-typed questions are not sent to any AI.

Please pick one of the suggested questions below to see a sample answer. In the full version the assistant answers any technical question using the company's knowledge base, standards and product catalog.`,
};

/** Normalises Persian/Arabic letter forms, digits, spacing and punctuation for matching. */
export function normalizeQuestion(text: string): string {
  return text
    .replace(/[يى]/g, "ی")
    .replace(/ك/g, "ک")
    .replace(/[ً-ٰٟ]/g, "")
    .replace(/[‌‍‎‏]/g, " ")
    .replace(/[۰-۹]/g, (d) => String("۰۱۲۳۴۵۶۷۸۹".indexOf(d)))
    .replace(/[٠-٩]/g, (d) => String("٠١٢٣٤٥٦٧٨٩".indexOf(d)))
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
}

function tokens(text: string): Set<string> {
  return new Set(normalizeQuestion(text).split(" ").filter((t) => t.length > 1));
}

/** Share of the sample's words present in the typed text (0..1). */
function overlap(typed: string, sample: string): number {
  const want = tokens(sample);
  if (want.size === 0) return 0;
  const have = tokens(typed);
  let hit = 0;
  for (const t of want) if (have.has(t)) hit += 1;
  return hit / want.size;
}

/** Sample questions in the order they are offered as chips. */
export function demoQuestions(locale: DemoLocale): { id: string; text: string }[] {
  return DEMO_SAMPLES.map((s) => ({ id: s.id, text: s.question[locale] }));
}

function looksPersian(text: string): boolean {
  return /[؀-ۿ]/.test(text);
}

/**
 * Finds the scripted answer for a question. A sample matches when the typed
 * text is the sample question (in either language) or shares at least 80% of
 * its words; anything else gets the polite demo fallback. The answer language
 * follows the UI locale.
 */
export function findDemoAnswer(text: string, locale: DemoLocale): DemoAnswer {
  const normalized = normalizeQuestion(text);
  let best: { sample: DemoSample; score: number } | null = null;
  for (const sample of DEMO_SAMPLES) {
    for (const q of [sample.question.fa, sample.question.en]) {
      const score = normalizeQuestion(q) === normalized ? 1 : overlap(text, q);
      if (!best || score > best.score) best = { sample, score };
    }
  }
  if (normalized && best && best.score >= 0.8) {
    const { sample } = best;
    return {
      id: sample.id,
      content: sample.answer[locale],
      sources: sample.sources[locale],
      product: sample.product?.[locale],
    };
  }
  const replyLocale: DemoLocale = normalized ? (looksPersian(text) ? "fa" : "en") : locale;
  return { id: "fallback", content: FALLBACK[replyLocale], sources: [] };
}

/** Splits an answer into small word-sized pieces that keep all whitespace. */
export function chunkAnswer(text: string): string[] {
  return text.match(/\s*\S+/g) ?? [];
}

/**
 * Streams an answer piece by piece through `onChunk` with a short delay,
 * imitating the real assistant's streamed reply. Resolves with the full text;
 * stops early (resolving with what was sent) when `signal` aborts.
 */
export function streamDemoAnswer(
  text: string,
  onChunk: (soFar: string) => void,
  { delayMs = 18, signal }: { delayMs?: number; signal?: AbortSignal } = {},
): Promise<string> {
  const pieces = chunkAnswer(text);
  return new Promise((resolve) => {
    let soFar = "";
    let i = 0;
    const step = () => {
      if (signal?.aborted || i >= pieces.length) {
        resolve(soFar);
        return;
      }
      soFar += pieces[i];
      i += 1;
      onChunk(soFar);
      setTimeout(step, delayMs);
    };
    setTimeout(step, delayMs);
  });
}
