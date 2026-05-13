# TriLink - شرح سريع بالعربي

**Replacing wasta with proof.**

TriLink هو مشروع توظيف ذكي للسوق الأردني. فكرته أن المطابقة بين المرشح والوظيفة تكون مبنية على المهارات والأدلة، وليس الواسطة.

## ماذا يفعل المشروع؟

- **Candidate**: المرشح يختار CV جاهز أو يرفع CV بصيغة PDF/TXT، والنظام يعطيه أفضل الوظائف المناسبة، المهارات الناقصة، وخطوات تحسين.
- **Employer**: صاحب العمل يختار وظيفة، والنظام يعطيه أفضل المرشحين مع سبب الاختيار، نقاط القوة، المخاوف، وأسئلة المقابلة المقترحة.
- **Dashboard**: يعرض أكثر المهارات المطلوبة في الوظائف الموجودة داخل البيانات.

## طريقة التشغيل

أنشئ البيئة الافتراضية:

```bash
python -m venv .venv
```

فعّلها على Windows:

```bash
.venv\Scripts\activate
```

فعّلها على Mac/Linux:

```bash
source .venv/bin/activate
```

ثبّت المكتبات:

```bash
pip install -r requirements.txt
```

> **ملاحظة — أول تشغيل live:** في أول مرة تستخدم فيها live matching، سيتم تنزيل نموذج التضمين
> (`paraphrase-multilingual-MiniLM-L12-v2`، حجمه ~120 ميجابايت) من Hugging Face تلقائيًا.
> هذا يأخذ بضع دقائق على الإنترنت البطيء. التشغيلات اللاحقة تستخدم النموذج المخزن.

شغّل المشروع:

```bash
python run.py
```

أو:

```bash
streamlit run ui/Home.py
```

## وضع الديمو (بدون مفتاح API)

المشروع يعمل فورًا في وضع الديمو. النتائج المحسوبة مسبقًا مخزنة في `data/cache/` وتُحمَّل بشكل فوري دون الاتصال بـ Gemini.

## إعداد Live Matching

1. انسخ ملف المثال:

```bash
cp .env.example .env       # Mac/Linux
copy .env.example .env     # Windows
```

2. افتح `.env` وأضف مفتاح Gemini:

```env
GEMINI_API_KEY=your_key_here
```

احصل على مفتاح مجاني من: https://aistudio.google.com/app/apikey

3. أعد تحميل التطبيق — الشريط الجانبي سيظهر **"Live Gemini ready"**.

`HF_TOKEN` اختياري. نموذج التضمين عام ولا يحتاج token.

## أوامر مفيدة

فحص جاهزية الملفات:

```bash
python scripts/health_check.py
```

يعرض هذا الأمر حالة كل مكون: `PASS` / `WARN` / `FAIL`.

إعادة بناء قاعدة Chroma إذا حذفت `data/chroma`:

```bash
python scripts/rebuild_chroma.py
```

بعد الانتهاء، أعد تشغيل التطبيق حتى يتصل بالقاعدة الجديدة.

إعادة توليد نتائج الديمو المخزنة (يحتاج مفتاح Gemini):

```bash
python scripts/batch_cache.py --force
```

## ترتيب الملفات

```text
trylink/
├── run.py
├── .env.example
├── ui/
│   ├── Home.py
│   └── pages/
│       ├── 1_Candidate.py
│       ├── 2_Employer.py
│       └── 3_Dashboard.py
├── core/
│   ├── config.py
│   ├── prompts.py
│   ├── db.py
│   ├── cv_parser.py
│   ├── job_parser.py
│   └── matcher.py
├── scripts/
│   ├── health_check.py
│   ├── rebuild_chroma.py
│   ├── batch_cache.py
│   └── باقي سكربتات تجهيز البيانات
├── data/
│   ├── cache/
│   ├── chroma/
│   ├── processed/
│   ├── raw/cvs/
│   └── showcase.json
├── .streamlit/config.toml
└── requirements.txt
```

## أهم الملفات التي ستعدل عليها غالبًا

- `ui/Home.py`: صفحة البداية والنص التسويقي.
- `ui/pages/1_Candidate.py`: صفحة المرشح ورفع CV.
- `ui/pages/2_Employer.py`: صفحة صاحب العمل.
- `ui/pages/3_Dashboard.py`: لوحة المهارات والفلاتر.
- `core/config.py`: المسارات، أسماء الموديلات، وإعدادات المشروع.
- `core/prompts.py`: تعليمات Gemini.
- `core/matcher.py`: منطق المطابقة بين ChromaDB و Gemini.
- `data/showcase.json`: الخيارات المعروضة في الديمو.

## استكشاف الأخطاء

### GEMINI_API_KEY غير محدد

- تأكد أن ملف `.env` موجود في جذر المشروع (نفس مجلد `run.py`).
- تأكد أن الملف يحتوي على `GEMINI_API_KEY=مفتاحك` بدون مسافات حول `=`.
- أعد تحميل الصفحة — التطبيق يقرأ `.env` من جديد في كل تحميل.

### Gemini 503 / الخادم مشغول

التطبيق يعيد المحاولة تلقائيًا حتى 3 مرات مع انتظار متزايد (1 ثانية، ثم 2 ثانية).
إذا فشلت كل المحاولات، تظهر رسالة واضحة. انتظر 30–60 ثانية وحاول مجددًا.

### ChromaDB مفقودة أو فارغة

```bash
python scripts/rebuild_chroma.py
```

ثم أعد تشغيل التطبيق.

### ملف PDF لا يحتوي على نص قابل للاستخراج

الـ PDF على الأرجح ممسوح ضوئيًا (scanned). هذا النوع غير مدعوم حاليًا لأن OCR غير مفعّل.
حوّل الـ PDF إلى نص عادي، أو استخدم ملف `.txt` بدلاً منه.

### رسائل torchvision في سجلات Streamlit

هذه الرسائل مكبوتة عبر إعداد `fileWatcherType = "none"` في `.streamlit/config.toml`.
إذا استمرت الرسائل، تأكد أن هذا الإعداد موجود في الملف.

## لا ترفع هذه الملفات

```text
.venv/
venv/
__pycache__/
*.pyc
.env
```

يمكنك حذف `data/chroma/` لتقليص حجم الأرشيف — شغّل `python scripts/rebuild_chroma.py` بعد الاستخراج.
