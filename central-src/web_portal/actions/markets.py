"""قاموس أسواق «منشئ الجمهور الذكي» (نسخة ثابتة من smart_audience/pages.py MK): كلمة المنتج (عربي/إنكليزي) → كلمات بحث إنكليزية لـtiktok.recommend_interests. تُستعمل لتوسيع اسم المنتج لاقتراحات اهتمامات كثيرة قريبة.
المفاتيح: l اسم السوق، w كلمات تطابق، d مباشر، r مرتبط، n قريب، a واسع. مولَّد آلياً: لا تعدّل يدوياً."""
MARKETS = {
"bty": {
"l": "🧴 عناية بالبشرة / تبييض",
"w": [
"تبييض",
"بشره",
"كريم",
"عنايه",
"سيروم",
"تصبغ",
"تفتيح",
"whitening",
"skin",
"cream",
"serum"
],
"d": [
"skin whitening",
"skin brightening",
"pigmentation"
],
"r": [
"skincare",
"body care",
"personal care"
],
"n": [
"cosmetics",
"beauty",
"makeup"
],
"a": [
"hair care",
"beauty salon"
]
},
"hair": {
"l": "💇 شعر وصبغات",
"w": [
"شعر",
"صبغ",
"صبغه",
"شامبو",
"كيراتين",
"حنه",
"hair",
"dye",
"shampoo",
"keratin"
],
"d": [
"hair dye",
"hair color",
"hair coloring"
],
"r": [
"hair care",
"hair treatment",
"shampoo"
],
"n": [
"beauty salon",
"hair salon",
"hairstyle"
],
"a": [
"skincare",
"beauty"
]
},
"mkp": {
"l": "💄 مكياج ومستحضرات تجميل",
"w": [
"مكياج",
"روج",
"ماسكرا",
"تجميل",
"مستحضرات",
"makeup",
"cosmetics",
"lipstick"
],
"d": [
"makeup",
"lipstick",
"mascara"
],
"r": [
"cosmetics",
"beauty products",
"makeup tutorial"
],
"n": [
"beauty",
"skincare",
"fashion"
],
"a": [
"hair care",
"nail art"
]
},
"mob": {
"l": "📱 موبايلات وإلكترونيات",
"w": [
"موبايل",
"هاتف",
"جوال",
"ايفون",
"سامسونج",
"شاحن",
"سماعه",
"mobile",
"phone",
"iphone",
"samsung"
],
"d": [
"smartphone",
"mobile phone",
"iphone"
],
"r": [
"android",
"phone accessories",
"mobile accessories"
],
"n": [
"gadgets",
"technology",
"electronics"
],
"a": [
"gaming",
"tech reviews"
]
},
"clo": {
"l": "👗 ملابس وأزياء",
"w": [
"ملابس",
"قميص",
"فستان",
"بنطلون",
"جاكيت",
"عبايه",
"حذاء",
"احذيه",
"clothes",
"dress",
"shirt",
"fashion"
],
"d": [
"clothes",
"fashion",
"dresses"
],
"r": [
"outfit",
"streetwear"
],
"n": [
"shoes",
"accessories",
"style"
],
"a": [
"beauty",
"bags"
]
},
"prf": {
"l": "🌸 عطور",
"w": [
"عطر",
"عطور",
"بخور",
"دهن عود",
"perfume",
"fragrance",
"cologne"
],
"d": [
"perfume",
"fragrance",
"cologne"
],
"r": [
"luxury",
"body spray",
"beauty"
],
"n": [
"fashion",
"gifts"
],
"a": [
"skincare",
"makeup"
]
},
"fod": {
"l": "🍰 مطاعم وأكل وحلويات",
"w": [
"مطعم",
"اكل",
"حلويات",
"كيك",
"قهوه",
"وجبات",
"food",
"cake",
"coffee",
"restaurant"
],
"d": [
"food",
"desserts",
"restaurant"
],
"r": [
"cooking",
"recipes",
"coffee"
],
"n": [
"foodie",
"baking"
],
"a": [
"travel",
"lifestyle"
]
},
"hom": {
"l": "🏠 أثاث ومنزل",
"w": [
"اثاث",
"مطبخ",
"ديكور",
"منزل",
"furniture",
"decor",
"kitchen"
],
"d": [
"furniture",
"home decor",
"kitchen"
],
"r": [
"interior design",
"home improvement",
"diy"
],
"n": [
"home",
"organization"
],
"a": [
"gardening",
"lifestyle"
]
},
"kid": {
"l": "🧸 أطفال وألعاب",
"w": [
"اطفال",
"طفل",
"العاب",
"حفاضات",
"رضيع",
"kids",
"baby",
"toys"
],
"d": [
"baby products",
"kids toys",
"toys"
],
"r": [
"parenting",
"kids fashion",
"baby care"
],
"n": [
"family",
"education"
],
"a": [
"gaming",
"lifestyle"
]
},
"wat": {
"l": "⌚ ساعات",
"w": [
"ساعه",
"ساعات",
"watch",
"watches",
"smartwatch",
"رولكس"
],
"d": [
"watches",
"smart watch",
"luxury watches"
],
"r": [
"wristwatch",
"men fashion",
"accessories"
],
"n": [
"gadgets",
"fashion"
],
"a": [
"jewelry",
"luxury"
]
},
"bag": {
"l": "👜 حقائب وأحذية",
"w": [
"حقيبه",
"حقايب",
"شنطه",
"شنط",
"جزمه",
"نعال",
"صندل",
"bag",
"handbag",
"shoes",
"sneakers"
],
"d": [
"handbags",
"shoes",
"sneakers"
],
"r": [
"bags",
"footwear",
"designer bags"
],
"n": [
"fashion",
"accessories"
],
"a": [
"shopping",
"beauty"
]
},
"spt": {
"l": "🏋️ رياضة ولياقة",
"w": [
"رياضه",
"لياقه",
"جيم",
"نادي رياضي",
"تمارين",
"بروتين",
"gym",
"fitness",
"workout",
"protein"
],
"d": [
"fitness",
"gym",
"workout"
],
"r": [
"bodybuilding",
"sports nutrition",
"yoga"
],
"n": [
"health",
"running"
],
"a": [
"football",
"lifestyle"
]
},
"hlt": {
"l": "💊 صحة ومكملات غذائية",
"w": [
"مكملات",
"فيتامين",
"فيتامينات",
"تنحيف",
"رجيم",
"دايت",
"صحه",
"vitamin",
"supplement",
"diet",
"weight loss"
],
"d": [
"health supplements",
"vitamins",
"weight loss"
],
"r": [
"nutrition",
"healthy eating",
"wellness"
],
"n": [
"fitness",
"diet"
],
"a": [
"skincare",
"lifestyle"
]
},
"med": {
"l": "🦷 عيادات وخدمات طبية",
"w": [
"عياده",
"اسنان",
"طبيب",
"دكتور",
"تقويم",
"بوتوكس",
"ليزر",
"dental",
"clinic",
"dentist",
"doctor"
],
"d": [
"dental care",
"dermatology",
"cosmetic surgery"
],
"r": [
"clinic",
"medical",
"health care"
],
"n": [
"beauty",
"skincare"
],
"a": [
"wellness",
"lifestyle"
]
},
"car": {
"l": "🚗 سيارات وملحقاتها",
"w": [
"سياره",
"سيارات",
"اطارات",
"زيت محرك",
"قطع غيار",
"car",
"cars",
"tires",
"auto",
"motorcycle"
],
"d": [
"cars",
"car accessories",
"auto parts"
],
"r": [
"automotive",
"car care",
"tuning"
],
"n": [
"motorcycles",
"travel"
],
"a": [
"technology",
"gadgets"
]
},
"rea": {
"l": "🏡 عقارات",
"w": [
"عقار",
"عقارات",
"شقه",
"شقق",
"ارض",
"اراضي",
"بيت للبيع",
"real estate",
"property",
"apartment"
],
"d": [
"real estate",
"property",
"apartments"
],
"r": [
"home buying",
"investment",
"interior design"
],
"n": [
"home",
"finance"
],
"a": [
"business",
"luxury"
]
},
"edu": {
"l": "🎓 تعليم ودورات",
"w": [
"دوره",
"دورات",
"تعليم",
"كورس",
"كورسات",
"لغه",
"محاضره",
"course",
"courses",
"education",
"training"
],
"d": [
"online courses",
"education",
"learning"
],
"r": [
"study",
"languages",
"training"
],
"n": [
"career",
"self improvement"
],
"a": [
"business",
"technology"
]
},
"trv": {
"l": "✈️ سفر وسياحة",
"w": [
"سفر",
"سياحه",
"فندق",
"فنادق",
"رحله",
"رحلات",
"حجز طيران",
"travel",
"hotel",
"tourism",
"flight"
],
"d": [
"travel",
"hotels",
"tourism"
],
"r": [
"vacation",
"flights",
"adventure"
],
"n": [
"photography",
"lifestyle"
],
"a": [
"food",
"shopping"
]
},
"gam": {
"l": "🎮 ألعاب فيديو",
"w": [
"العاب فيديو",
"بلايستيشن",
"قيمنج",
"ببجي",
"فورتنايت",
"gaming",
"playstation",
"xbox",
"pubg"
],
"d": [
"video games",
"gaming",
"mobile games"
],
"r": [
"esports",
"game streaming",
"playstation"
],
"n": [
"technology",
"gadgets"
],
"a": [
"anime",
"music"
]
},
"pet": {
"l": "🐱 حيوانات أليفة",
"w": [
"قطط",
"قطه",
"كلاب",
"كلب",
"حيوانات اليفه",
"طيور",
"pet",
"pets",
"cat",
"dog"
],
"d": [
"pets",
"cats",
"dogs"
],
"r": [
"pet care",
"pet food",
"animals"
],
"n": [
"family",
"lifestyle"
],
"a": [
"home",
"nature"
]
},
"cln": {
"l": "🧼 تنظيف ومستلزمات منزلية",
"w": [
"تنظيف",
"منظفات",
"غسيل",
"معقم",
"مطهر",
"cleaning",
"detergent",
"laundry"
],
"d": [
"cleaning products",
"household",
"laundry"
],
"r": [
"home organization",
"housekeeping",
"kitchen"
],
"n": [
"home",
"family"
],
"a": [
"diy",
"lifestyle"
]
},
"app": {
"l": "🔌 أجهزة كهربائية ومنزلية",
"w": [
"كهربائيه",
"اجهزه",
"ثلاجه",
"غساله",
"مكيف",
"خلاط",
"مكنسه",
"appliance",
"appliances",
"refrigerator",
"blender"
],
"d": [
"home appliances",
"kitchen appliances",
"electronics"
],
"r": [
"small appliances",
"smart home",
"air conditioner"
],
"n": [
"home",
"technology"
],
"a": [
"gadgets",
"shopping"
]
},
"wed": {
"l": "💒 أعراس ومناسبات",
"w": [
"عرس",
"اعراس",
"زفاف",
"عروس",
"خطوبه",
"مناسبات",
"حفله",
"wedding",
"bridal",
"party"
],
"d": [
"wedding",
"bridal",
"event planning"
],
"r": [
"party",
"gifts",
"flowers"
],
"n": [
"fashion",
"beauty"
],
"a": [
"photography",
"home decor"
]
},
"nut": {
"l": "🍯 عسل وتمور ومواد غذائية",
"w": [
"عسل",
"تمر",
"تمور",
"بهارات",
"مكسرات",
"زيت زيتون",
"honey",
"dates",
"nuts",
"spices"
],
"d": [
"honey",
"dates",
"organic food"
],
"r": [
"healthy food",
"snacks",
"spices"
],
"n": [
"food",
"cooking"
],
"a": [
"health",
"lifestyle"
]
},
"stn": {
"l": "🎁 هدايا وقرطاسية",
"w": [
"هدايا",
"هديه",
"قرطاسيه",
"دفاتر",
"اقلام",
"gift",
"gifts",
"stationery"
],
"d": [
"gifts",
"gift ideas",
"stationery"
],
"r": [
"crafts",
"handmade",
"school supplies"
],
"n": [
"family",
"decor"
],
"a": [
"education",
"art"
]
},
"cur": {
"l": "🪟 ستائر وديكور نوافذ",
"w": [
"ستائر",
"ستاره",
"برادي",
"براده",
"قماش",
"اقمشه",
"curtain",
"curtains",
"blinds",
"fabric"
],
"d": [
"curtains",
"window blinds",
"home textiles"
],
"r": [
"home decor",
"interior design",
"fabric"
],
"n": [
"home",
"furniture"
],
"a": [
"diy",
"lifestyle"
]
},
"rug": {
"l": "🧶 سجاد وموكيت",
"w": [
"سجاد",
"سجاده",
"موكيت",
"بساط",
"carpet",
"rug",
"rugs"
],
"d": [
"rugs",
"carpets",
"home flooring"
],
"r": [
"home decor",
"interior design",
"living room"
],
"n": [
"home",
"furniture"
],
"a": [
"diy",
"lifestyle"
]
},
"ofc": {
"l": "🪑 أثاث ومستلزمات مكتبية",
"w": [
"اثاث مكتبي",
"كرسي مكتب",
"مكتب عمل",
"office furniture",
"office chair",
"desk"
],
"d": [
"office furniture",
"office chair",
"desk setup"
],
"r": [
"home office",
"workspace",
"productivity"
],
"n": [
"business",
"interior design"
],
"a": [
"technology",
"gadgets"
]
},
"bed": {
"l": "🛏️ مفروشات وفرش",
"w": [
"مفروشات",
"فراش",
"مرتبه",
"مخده",
"لحاف",
"بطانيه",
"فرشه",
"mattress",
"bedding",
"pillow",
"blanket"
],
"d": [
"bedding",
"mattress",
"pillows"
],
"r": [
"bedroom",
"home textiles",
"sleep"
],
"n": [
"home",
"furniture"
],
"a": [
"health",
"lifestyle"
]
},
"kit": {
"l": "🍳 أواني ومستلزمات مطبخ",
"w": [
"قدور",
"طناجر",
"اواني",
"صحون",
"مستلزمات مطبخ",
"cookware",
"kitchenware",
"pots",
"utensils"
],
"d": [
"cookware",
"kitchenware",
"kitchen tools"
],
"r": [
"cooking",
"kitchen gadgets",
"home cooking"
],
"n": [
"home",
"food"
],
"a": [
"lifestyle",
"shopping"
]
},
"lit": {
"l": "💡 إضاءة وثريات",
"w": [
"اضاءه",
"ثريا",
"ثريات",
"انارة",
"اباجوره",
"lighting",
"chandelier",
"lamp",
"led lights"
],
"d": [
"lighting",
"chandeliers",
"led lights"
],
"r": [
"home decor",
"interior design",
"lamps"
],
"n": [
"home",
"electronics"
],
"a": [
"diy",
"lifestyle"
]
},
"tol": {
"l": "🛠️ عدد وأدوات",
"w": [
"عدد وادوات",
"مثقاب",
"براغي",
"هاردوير",
"tools",
"hardware",
"drill",
"power tools"
],
"d": [
"power tools",
"hardware",
"hand tools"
],
"r": [
"diy",
"home improvement",
"construction"
],
"n": [
"home",
"car care"
],
"a": [
"business",
"lifestyle"
]
},
"bld": {
"l": "🧱 مواد بناء وسباكة",
"w": [
"مواد بناء",
"سباكه",
"حدايد",
"سيراميك",
"كاشي",
"صبغ جدران",
"ابواب",
"شبابيك",
"construction",
"plumbing",
"tiles"
],
"d": [
"building materials",
"tiles",
"plumbing"
],
"r": [
"construction",
"home improvement",
"renovation"
],
"n": [
"real estate",
"interior design"
],
"a": [
"business",
"diy"
]
},
"gar": {
"l": "🪴 حدائق ونباتات",
"w": [
"حديقه",
"حدائق",
"نباتات",
"زرع",
"ورد",
"اشجار",
"garden",
"plants",
"flowers",
"gardening"
],
"d": [
"gardening",
"plants",
"flowers"
],
"r": [
"home garden",
"outdoor living",
"landscaping"
],
"n": [
"home",
"nature"
],
"a": [
"diy",
"lifestyle"
]
},
"cyc": {
"l": "🚲 دراجات وسكوترات",
"w": [
"دراجه",
"دراجات",
"سكوتر",
"bicycle",
"bike",
"scooter"
],
"d": [
"bicycles",
"electric scooters",
"cycling"
],
"r": [
"bike accessories",
"outdoor sports",
"e-bike"
],
"n": [
"fitness",
"travel"
],
"a": [
"gadgets",
"lifestyle"
]
},
"cmp": {
"l": "⛺ تخييم ورحلات برية",
"w": [
"تخييم",
"خيمه",
"كشته",
"رحلات بريه",
"camping",
"tent",
"outdoor"
],
"d": [
"camping",
"tents",
"outdoor gear"
],
"r": [
"hiking",
"adventure",
"survival"
],
"n": [
"travel",
"nature"
],
"a": [
"fishing",
"lifestyle"
]
},
"fsh": {
"l": "🎣 صيد وسمك",
"w": [
"سنارة",
"صنارة",
"معدات صيد",
"صيد سمك",
"fishing",
"angling"
],
"d": [
"fishing",
"fishing gear",
"angling"
],
"r": [
"outdoor",
"boats",
"nature"
],
"n": [
"camping",
"travel"
],
"a": [
"lifestyle",
"sports"
]
},
"men": {
"l": "👔 ملابس رجالية",
"w": [
"رجالي",
"رجاليه",
"دشداشه",
"بدله",
"men",
"mens",
"suit"
],
"d": [
"s fashion\", ",
", "
],
"r": [
"mens style",
"grooming",
"shoes"
],
"n": [
"fashion",
"accessories"
],
"a": [
"watches",
"fitness"
]
},
"wom": {
"l": "🧕 أزياء نسائية وحجاب",
"w": [
"نسائي",
"نسائيه",
"حجاب",
"ازياء نسائيه",
"hijab",
"womens"
],
"d": [
"hijab fashion",
"s fashion\", "
],
"r": [
"dresses",
"scarves",
"abaya"
],
"n": [
"fashion",
"beauty"
],
"a": [
"shopping",
"accessories"
]
},
"kcl": {
"l": "👶 ملابس أطفال",
"w": [
"ملابس اطفال",
"ملابس اولاد",
"ملابس بنات",
"kids clothes",
"baby clothes"
],
"d": [
"kids clothes",
"baby clothes",
"kids fashion"
],
"r": [
"parenting",
"baby care",
"school uniforms"
],
"n": [
"family",
"fashion"
],
"a": [
"toys",
"education"
]
},
"und": {
"l": "🩴 بيجامات وملابس منزلية",
"w": [
"بيجامه",
"بجامه",
"ملابس نوم",
"ملابس منزليه",
"pajamas",
"sleepwear",
"loungewear"
],
"d": [
"pajamas",
"sleepwear",
"loungewear"
],
"r": [
"home wear",
"comfort",
"fashion"
],
"n": [
"fashion",
"home"
],
"a": [
"shopping",
"lifestyle"
]
},
"gls": {
"l": "🕶️ نظارات وبصريات",
"w": [
"نظارات",
"نظاره",
"نضاره",
"عدسات",
"sunglasses",
"glasses",
"eyewear"
],
"d": [
"sunglasses",
"eyewear",
"glasses"
],
"r": [
"fashion accessories",
"optical",
"style"
],
"n": [
"fashion",
"accessories"
],
"a": [
"beauty",
"travel"
]
},
"grm": {
"l": "🧔 عناية بالرجل وحلاقة",
"w": [
"لحيه",
"حلاقه",
"ماكينه حلاقه",
"عناية بالرجل",
"beard",
"shaving",
"grooming"
],
"d": [
"beard care",
"grooming",
"shaving"
],
"r": [
"mens grooming",
"barber",
"skincare"
],
"n": [
"men fashion",
"fitness"
],
"a": [
"fragrance",
"lifestyle"
]
},
"nal": {
"l": "💅 أظافر ورموش",
"w": [
"اظافر",
"رموش",
"مانيكير",
"نيل",
"nails",
"lashes",
"manicure"
],
"d": [
"nail art",
"lashes",
"manicure"
],
"r": [
"beauty salon",
"nail polish",
"eyelash extensions"
],
"n": [
"makeup",
"beauty"
],
"a": [
"skincare",
"fashion"
]
},
"sal": {
"l": "💆 صالونات وسبا",
"w": [
"صالون",
"حلاق",
"سبا",
"مساج",
"salon",
"spa",
"massage",
"barber"
],
"d": [
"beauty salon",
"spa",
"barber shop"
],
"r": [
"hair salon",
"massage",
"wellness"
],
"n": [
"beauty",
"skincare"
],
"a": [
"lifestyle",
"fashion"
]
},
"hrb": {
"l": "🌿 أعشاب ومنتجات طبيعية",
"w": [
"اعشاب",
"عطاره",
"زيوت طبيعيه",
"منتجات طبيعيه",
"herbal",
"natural",
"organic",
"essential oils"
],
"d": [
"herbal",
"natural remedies",
"essential oils"
],
"r": [
"organic",
"wellness",
"aromatherapy"
],
"n": [
"health",
"skincare"
],
"a": [
"food",
"lifestyle"
]
},
"cam": {
"l": "📹 كاميرات مراقبة وأمان",
"w": [
"كاميرا مراقبه",
"كاميرات",
"مراقبه",
"انذار",
"cctv",
"security camera",
"smart home"
],
"d": [
"security cameras",
"smart home",
"home security"
],
"r": [
"cctv",
"gadgets",
"surveillance"
],
"n": [
"technology",
"electronics"
],
"a": [
"home",
"business"
]
},
"sol": {
"l": "☀️ طاقة شمسية ومولدات",
"w": [
"طاقه شمسيه",
"الواح شمسيه",
"مولده",
"مولدات",
"انفرتر",
"solar",
"generator",
"inverter"
],
"d": [
"solar panels",
"solar energy",
"generators"
],
"r": [
"renewable energy",
"inverter",
"batteries"
],
"n": [
"electronics",
"home improvement"
],
"a": [
"technology",
"business"
]
},
"pcs": {
"l": "💻 لابتوب وكمبيوتر",
"w": [
"لابتوب",
"كمبيوتر",
"حاسوب",
"طابعه",
"laptop",
"computer",
"printer"
],
"d": [
"laptops",
"computers",
"pc hardware"
],
"r": [
"tech reviews",
"gaming pc",
"office"
],
"n": [
"technology",
"electronics"
],
"a": [
"gaming",
"business"
]
},
"prt": {
"l": "🎨 تصميم وطباعة",
"w": [
"طباعه",
"تصميم",
"لوغو",
"شعار",
"موقع الكتروني",
"design",
"printing",
"logo",
"branding"
],
"d": [
"graphic design",
"printing",
"branding"
],
"r": [
"logo design",
"web design",
"marketing"
],
"n": [
"business",
"technology"
],
"a": [
"advertising",
"social media"
]
},
"mkt": {
"l": "📣 تسويق وخدمات رقمية",
"w": [
"تسويق",
"ادارة حسابات",
"سوشيال",
"marketing",
"advertising",
"social media",
"seo"
],
"d": [
"digital marketing",
"social media marketing",
"advertising"
],
"r": [
"seo",
"branding",
"content creation"
],
"n": [
"business",
"entrepreneurship"
],
"a": [
"technology",
"education"
]
},
"pho": {
"l": "📸 تصوير وفيديو",
"w": [
"تصوير",
"مصور",
"مونتاج",
"photography",
"videography",
"photographer"
],
"d": [
"photography",
"videography",
"photo editing"
],
"r": [
"wedding photography",
"camera",
"content creation"
],
"n": [
"wedding",
"travel"
],
"a": [
"art",
"technology"
]
},
"bev": {
"l": "🧃 عصائر ومشروبات وآيس كريم",
"w": [
"عصير",
"مشروبات",
"شاي",
"كافيه",
"ايس كريم",
"smoothie",
"juice",
"ice cream",
"tea"
],
"d": [
"juice",
"smoothies",
"tea"
],
"r": [
"cafe",
"ice cream",
"drinks"
],
"n": [
"food",
"healthy eating"
],
"a": [
"lifestyle",
"travel"
]
},
"mea": {
"l": "🥩 لحوم ومأكولات بحرية",
"w": [
"لحوم",
"لحم",
"دجاج",
"سمك",
"مجمدات",
"meat",
"chicken",
"seafood"
],
"d": [
"meat",
"seafood",
"bbq"
],
"r": [
"grilling",
"cooking",
"recipes"
],
"n": [
"food",
"cooking"
],
"a": [
"restaurant",
"lifestyle"
]
},
"cwa": {
"l": "🧽 غسيل وتلميع سيارات",
"w": [
"غسيل سيارات",
"تلميع",
"سيراميك سيارات",
"car wash",
"detailing",
"polish"
],
"d": [
"car detailing",
"car wash",
"car care"
],
"r": [
"auto",
"car accessories",
"cleaning"
],
"n": [
"cars",
"tuning"
],
"a": [
"diy",
"lifestyle"
]
},
"cdl": {
"l": "🚘 معارض وتأجير سيارات",
"w": [
"معرض سيارات",
"بيع سيارات",
"ايجار سيارات",
"سيارات للبيع",
"car dealership",
"used cars",
"car rental"
],
"d": [
"used cars",
"car dealership",
"car rental"
],
"r": [
"automotive",
"cars",
"auto finance"
],
"n": [
"travel",
"business"
],
"a": [
"finance",
"real estate"
]
},
"shp": {
"l": "📦 متاجر وشحن وتجارة إلكترونية",
"w": [
"شحن",
"توصيل",
"استيراد",
"تجاره",
"متجر",
"delivery",
"shipping",
"import",
"online store",
"ecommerce"
],
"d": [
"online shopping",
"delivery",
"e-commerce"
],
"r": [
"shipping",
"small business",
"dropshipping"
],
"n": [
"business",
"entrepreneurship"
],
"a": [
"finance",
"marketing"
]
},
"ent": {
"l": "🎡 ترفيه وفعاليات",
"w": [
"مدينه العاب",
"ملاهي",
"ترفيه",
"سينما",
"فعاليات",
"amusement",
"entertainment",
"events"
],
"d": [
"entertainment",
"amusement park",
"family fun"
],
"r": [
"kids activities",
"events",
"theme park"
],
"n": [
"family",
"travel"
],
"a": [
"food",
"photography"
]
},
"mnt": {
"l": "🔧 صيانة وخدمات منزلية",
"w": [
"صيانه",
"تصليح",
"كهربائي",
"سباك",
"نجار",
"maintenance",
"repair",
"plumber",
"electrician"
],
"d": [
"home repair",
"maintenance",
"handyman"
],
"r": [
"plumbing",
"electrical",
"home improvement"
],
"n": [
"home",
"diy"
],
"a": [
"business",
"real estate"
]
},
"mdv": {
"l": "🩺 أجهزة ومعدات طبية",
"w": [
"جهاز ضغط",
"جهاز سكر",
"كمامه",
"معدات طبيه",
"medical equipment",
"blood pressure",
"mobility"
],
"d": [
"medical equipment",
"health monitors",
"mobility aids"
],
"r": [
"health care",
"wellness",
"elderly care"
],
"n": [
"health",
"family"
],
"a": [
"fitness",
"home"
]
},
"bok": {
"l": "📚 كتب ومكتبات",
"w": [
"كتاب",
"كتب",
"مكتبه",
"روايه",
"books",
"reading",
"novel"
],
"d": [
"books",
"reading",
"book lovers"
],
"r": [
"literature",
"education",
"study"
],
"n": [
"education",
"self improvement"
],
"a": [
"art",
"lifestyle"
]
},
"art": {
"l": "🖼️ لوحات وفن وديكور جداري",
"w": [
"لوحه",
"لوحات",
"رسم",
"خط عربي",
"ديكور جداري",
"painting",
"canvas",
"wall art"
],
"d": [
"wall art",
"painting",
"canvas art"
],
"r": [
"art",
"home decor",
"handmade"
],
"n": [
"interior design",
"crafts"
],
"a": [
"photography",
"gifts"
]
},
"hnd": {
"l": "🕯️ صناعات يدوية وشموع",
"w": [
"صناعه يدويه",
"هاندميد",
"شمع",
"شموع",
"صابون يدوي",
"handmade",
"candles",
"crafts"
],
"d": [
"handmade",
"candles",
"crafts"
],
"r": [
"diy",
"etsy",
"home decor"
],
"n": [
"gifts",
"art"
],
"a": [
"home",
"lifestyle"
]
},
"hjj": {
"l": "🕋 حج وعمرة وسياحة دينية",
"w": [
"عمره",
"حج",
"سياحه دينيه",
"umrah",
"hajj"
],
"d": [
"umrah",
"hajj",
"islamic travel"
],
"r": [
"travel",
"religion",
"pilgrimage"
],
"n": [
"islam",
"family"
],
"a": [
"travel",
"lifestyle"
]
},
"isl": {
"l": "📿 مستلزمات إسلامية",
"w": [
"سبحه",
"سجاده صلاه",
"مصحف",
"اسلامي",
"قران",
"islamic",
"prayer",
"quran"
],
"d": [
"islamic products",
"prayer",
"quran"
],
"r": [
"religion",
"modest fashion",
"gifts"
],
"n": [
"islam",
"family"
],
"a": [
"books",
"home decor"
]
},
"mat": {
"l": "🤰 مستلزمات حمل وولادة",
"w": [
"حامل",
"حمل",
"ولاده",
"مستلزمات حمل",
"pregnancy",
"maternity"
],
"d": [
"pregnancy",
"maternity",
"newborn"
],
"r": [
"baby care",
"parenting",
"motherhood"
],
"n": [
"family",
"health"
],
"a": [
"kids toys",
"wellness"
]
},
"net": {
"l": "📶 إنترنت وراوترات",
"w": [
"انترنت",
"راوتر",
"باقات",
"شبكه",
"internet",
"router",
"wifi"
],
"d": [
"internet",
"wifi",
"router"
],
"r": [
"technology",
"smart home",
"telecom"
],
"n": [
"electronics",
"business"
],
"a": [
"gadgets",
"gaming"
]
}
}
