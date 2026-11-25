"""Small, localized grammars for verifying recommendation intent and scope.

The provider supplies the final phrase. Restrict it to the vocabulary of the
selected operation so an otherwise valid action ID cannot license new claims,
unverified input names, or mutation instructions.
"""
import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    unscoped: tuple[str, ...]
    scoped: tuple[str, ...]
    topics: tuple[str, ...]


ACTIONS = (
    'inspect_missing_values', 'inspect_column_distribution', 'describe_column',
    'explain_analysis_failure', 'check_analysis_inputs', 'interpret_analysis_result',
    'check_analysis_assumptions', 'interpret_chart', 'compare_chart_groups',
    'explain_chart_filters',
)
TERMINAL_PUNCTUATION = '.?!。？！؟।'

# The pipe separates alternate phrasings for the same intent. Each grammar
# composes an intent phrase and an optional exact target supplied by the server.
LANGUAGES = {
    'en': Language(
        ('Check {topic}', 'Explain {topic}', 'Show me {topic}', 'Review {topic}',
         'Help me understand {topic}', 'Can you explain {topic}', 'Could you check {topic}',
         'What can you tell me about {topic}', 'Compare {topic}', 'Describe {topic}',
         'What are {topic}', 'How should I interpret {topic}', 'Please check {topic}'),
        ('{topic} for {target}', '{topic} in {target}', "{target}'s {topic}",
         '{topic} of {target}', '{topic} on {target}', '{topic} for the {target} column',
         '{topic} in the {target} column'),
        ('valid and missing values|missing values|missingness|the valid and missing values|the missing values|missing value counts|the counts of valid and missing values|the number of missing values',
         'the distribution|the value distribution|the distribution of values|the shape of the distribution|how values are distributed',
         'the data type|the column type|the column data type|the type and role|the column metadata',
         'the analysis failure|the failure reason|the recorded failure reason|why the analysis failed|why this analysis failed|why the analysis failed on this column',
         'the analysis inputs|the input requirements|the inputs to the analysis|the inputs for this analysis|the inputs',
         'the analysis result|the analysis results|the recorded result|the selected analysis result|the selected result|the Q–Q result|the Q-Q result|the Q–Q plot|the Q-Q plot',
         'the analysis assumptions|the method assumptions|the assumptions of this analysis|the assumptions|the assumptions of the method',
         'this chart|the chart|the selected chart|the chart results|the chart aggregates|the current chart|the values in this chart|what the chart shows',
         'the chart groups|the groups in this chart|the groups shown in the chart|the displayed groups|the groups in the chart|the visible groups',
         'the filters|the active filters|the chart filters|the current chart filters|the filters applied to the chart|the current filters|how the filters affect the chart|how the current filters affect the chart')),
    'ko': Language(
        ('{topic}을 확인해 줘', '{topic}를 확인해 줘', '{topic}을 확인해줘', '{topic}를 확인해줘',
         '{topic}을 설명해 줘', '{topic}를 설명해 줘', '{topic}을 설명해줘', '{topic}를 설명해줘',
         '{topic}을 보여 줘', '{topic}를 보여 줘', '{topic}을 알려 줘', '{topic}를 알려 줘',
         '{topic}을 살펴봐 줘', '{topic}를 살펴봐 줘', '{topic}을 해석해 줘', '{topic}를 해석해 줘',
         '{topic}을 비교해 줘', '{topic}를 비교해 줘', '{topic}을 비교해줘', '{topic}를 비교해줘',
         '{topic}을 확인해 주세요', '{topic}를 확인해 주세요', '{topic}을 설명해 주세요', '{topic}를 설명해 주세요',
         '{topic}을 볼 수 있을까', '{topic}를 볼 수 있을까'),
        ('{target}의 {topic}', '{target} 열의 {topic}', '{target} 컬럼의 {topic}',
         '{target}에서 {topic}', '{target}에서 확인한 {topic}', '{target} 열에서 {topic}'),
        ('유효값과 결측값|결측값|결측치|유효값과 결측값의 개수|결측값의 개수|결측값 수|결측치 수|유효값과 결측값 개수',
         '값의 분포|분포|분포 모양|데이터 분포',
         '데이터 타입|데이터 유형|열 유형|열의 데이터 타입|컬럼 타입|열의 유형',
         '분석 실패 이유|분석 실패 원인|실패 이유|실패 원인|실패 사유|기록된 실패 사유',
         '분석 입력|분석 입력값|입력값|입력 요건|분석에 쓰인 입력|분석 입력 조건',
         '분석 결과|선택한 분석 결과|기록된 분석 결과|Q–Q 결과|Q-Q 결과|Q–Q 플롯|Q-Q 플롯',
         '분석의 가정|분석 가정|분석 방법의 가정|분석 방법의 전제|방법의 가정',
         '현재 차트|이 차트|선택 차트|선택한 차트|차트 집계|차트에 표시된 값|차트의 집계 결과',
         '표시된 그룹|이 차트의 그룹|차트에 표시된 그룹|차트 그룹|현재 차트의 그룹',
         '현재 필터|적용된 필터|이 차트의 필터|차트 필터|필터 범위|필터의 영향|필터가 차트에 미치는 영향')),
    'ja': Language(
        ('{topic}を確認してください', '{topic}を教えてください', '{topic}を説明してください',
         '{topic}を見せてください', '{topic}を比較してください', '{topic}を解釈してください',
         '{topic}を確認できますか'),
        ('{target}の{topic}', '{target}列の{topic}', '{target}における{topic}'),
        ('有効値と欠損値|欠損値|欠損値の数', '分布|値の分布', 'データ型|列の型',
         '分析が失敗した理由|分析のエラー理由|失敗の原因', '分析の入力|入力要件', '分析結果|選択した分析結果',
         '分析の前提|分析手法の仮定', '現在のグラフ|このグラフ|グラフの集計値',
         '表示されたグループ|グラフ内のグループ', '現在のフィルター|グラフのフィルター|フィルターの影響')),
    'zh': Language(
        ('请查看{topic}', '请检查{topic}', '请解释{topic}', '请显示{topic}',
         '请比较{topic}', '帮我查看{topic}', '能否说明{topic}'),
        ('{target}的{topic}', '{target}列的{topic}'),
        ('有效值和缺失值|缺失值|缺失值数量', '分布|数值分布', '数据类型|列类型',
         '分析失败的原因|失败原因', '分析输入|输入条件', '分析结果|所选分析结果',
         '分析假设|方法假设', '当前图表|此图表|图表汇总值',
         '显示的分组|图表中的分组', '当前筛选条件|图表筛选条件|筛选的影响')),
    'de': Language(
        ('Prüfe {topic}', 'Erkläre {topic}', 'Zeige mir {topic}', 'Vergleiche {topic}',
         'Kannst du {topic} erklären', 'Bitte zeige {topic}'),
        ('{topic} in {target}', '{topic} für {target}', '{topic} der Spalte {target}'),
        ('gültige und fehlende Werte|fehlende Werte|die Anzahl fehlender Werte', 'die Verteilung|die Werteverteilung',
         'den Datentyp|den Spaltentyp', 'den Grund für den Analysefehler|die Fehlerursache',
         'die Analyseeingaben|die Eingabeanforderungen', 'das Analyseergebnis|das ausgewählte Analyseergebnis',
         'die Annahmen der Analyse|die Voraussetzungen der Methode', 'das aktuelle Diagramm|dieses Diagramm|die Diagrammwerte',
         'die angezeigten Gruppen|die Gruppen im Diagramm', 'die aktuellen Filter|die Diagrammfilter|die Auswirkungen der Filter')),
    'es': Language(
        ('Revisa {topic}', 'Explica {topic}', 'Muéstrame {topic}', 'Compara {topic}',
         '¿Puedes explicar {topic}', '¿Puedes revisar {topic}', 'Consulta {topic}'),
        ('{topic} de {target}', '{topic} en {target}', '{topic} de la columna {target}'),
        ('los valores válidos y faltantes|los valores faltantes|el número de valores faltantes', 'la distribución|la distribución de los valores',
         'el tipo de datos|el tipo de columna', 'el motivo del fallo del análisis|el motivo del error de análisis',
         'las entradas del análisis|los requisitos de entrada', 'el resultado del análisis|el resultado seleccionado',
         'los supuestos del análisis|los supuestos del método', 'el gráfico actual|este gráfico|los valores del gráfico',
         'los grupos mostrados|los grupos del gráfico', 'los filtros actuales|los filtros del gráfico|el efecto de los filtros')),
    'fr': Language(
        ('Vérifie {topic}', 'Explique {topic}', 'Montre-moi {topic}', 'Compare {topic}',
         'Peux-tu expliquer {topic}', 'Peux-tu vérifier {topic}'),
        ('{topic} de {target}', '{topic} dans {target}', '{topic} de la colonne {target}'),
        ("les valeurs valides et manquantes|les valeurs manquantes|le nombre de valeurs manquantes", 'la distribution|la distribution des valeurs',
         "le type de données|le type de la colonne", "la cause de l'échec de l'analyse|la raison de l'échec", "les entrées de l'analyse|les exigences d'entrée",
         "le résultat de l'analyse|le résultat sélectionné", "les hypothèses de l'analyse|les hypothèses de la méthode",
         'le graphique actuel|ce graphique|les valeurs du graphique', 'les groupes affichés|les groupes du graphique',
         'les filtres actuels|les filtres du graphique|les effets des filtres')),
    'pt': Language(
        ('Verifique {topic}', 'Explique {topic}', 'Mostre {topic}', 'Compare {topic}',
         'Você pode explicar {topic}', 'Pode verificar {topic}'),
        ('{topic} de {target}', '{topic} em {target}', '{topic} da coluna {target}'),
        ('os valores válidos e ausentes|os valores ausentes|a quantidade de valores ausentes', 'a distribuição|a distribuição dos valores',
         'o tipo de dados|o tipo da coluna', 'o motivo da falha da análise|a causa da falha', 'as entradas da análise|os requisitos de entrada',
         'o resultado da análise|o resultado selecionado', 'os pressupostos da análise|as premissas do método',
         'o gráfico atual|este gráfico|os valores do gráfico', 'os grupos exibidos|os grupos do gráfico',
         'os filtros atuais|os filtros do gráfico|o efeito dos filtros')),
    'ru': Language(
        ('Проверь {topic}', 'Объясни {topic}', 'Покажи {topic}', 'Сравни {topic}',
         'Можешь объяснить {topic}', 'Помоги понять {topic}'),
        ('{topic} для {target}', '{topic} в столбце {target}'),
        ('действительные и пропущенные значения|пропущенные значения|число пропущенных значений',
         'распределение|распределение значений', 'тип данных|тип столбца', 'причину ошибки анализа|причину ошибки',
         'входные данные анализа|требования к входным данным', 'результат анализа|выбранный результат анализа',
         'предпосылки анализа|допущения метода', 'текущий график|этот график|значения на графике',
         'показанные группы|группы на графике', 'текущие фильтры|фильтры графика|влияние фильтров')),
    'ar': Language(
        ('تحقق من {topic}', 'اشرح {topic}', 'أظهر لي {topic}', 'قارن {topic}', 'هل يمكنك شرح {topic}'),
        ('{topic} في {target}', '{topic} للعمود {target}', '{topic} في العمود {target}'),
        ('القيم الصالحة والمفقودة|القيم المفقودة|عدد القيم المفقودة', 'التوزيع|توزيع القيم', 'نوع البيانات|نوع العمود',
         'سبب فشل التحليل|سبب الخطأ', 'مدخلات التحليل|متطلبات الإدخال', 'نتيجة التحليل|نتيجة التحليل المحددة',
         'افتراضات التحليل|افتراضات الطريقة', 'المخطط الحالي|هذا المخطط|قيم المخطط', 'المجموعات المعروضة|المجموعات في المخطط',
         'عوامل التصفية الحالية|عوامل تصفية المخطط|أثر عوامل التصفية')),
    'hi': Language(
        ('{topic} की जाँच करें', '{topic} समझाइए', '{topic} दिखाइए', '{topic} की तुलना करें',
         'क्या आप {topic} समझा सकते हैं'),
        ('{target} के {topic}', '{target} में {topic}', '{target} कॉलम के {topic}'),
        ('मान्य और अनुपलब्ध मान|अनुपलब्ध मान|अनुपलब्ध मानों की संख्या', 'वितरण|मानों का वितरण', 'डेटा प्रकार|कॉलम का प्रकार',
         'विश्लेषण की विफलता का कारण|त्रुटि का कारण', 'विश्लेषण के इनपुट|इनपुट की आवश्यकताएँ', 'विश्लेषण का परिणाम|चुना गया विश्लेषण परिणाम',
         'विश्लेषण की मान्यताएँ|विधि की मान्यताएँ', 'मौजूदा चार्ट|इस चार्ट|चार्ट के मान',
         'दिखाए गए समूहों|चार्ट के समूहों', 'मौजूदा फ़िल्टर|चार्ट के फ़िल्टर|फ़िल्टर का प्रभाव')),
    'it': Language(
        ('Controlla {topic}', 'Spiega {topic}', 'Mostrami {topic}', 'Confronta {topic}',
         'Puoi spiegare {topic}', 'Puoi controllare {topic}'),
        ('{topic} di {target}', '{topic} in {target}', '{topic} della colonna {target}'),
        ('i valori validi e mancanti|i valori mancanti|il numero dei valori mancanti', 'la distribuzione|la distribuzione dei valori',
         'il tipo di dati|il tipo della colonna', "il motivo per cui l'analisi è fallita|la causa dell'errore",
         "gli input dell'analisi|i requisiti di input", "il risultato dell'analisi|il risultato selezionato",
         "le ipotesi dell'analisi|le ipotesi del metodo", 'il grafico attuale|questo grafico|i valori del grafico',
         'i gruppi mostrati|i gruppi del grafico', "i filtri attuali|i filtri del grafico|l'effetto dei filtri")),
}

# Compare is an operation of its own. It needs an explicit comparison request,
# and the same verbs cannot turn inputs or chart filters into ad hoc comparisons.
COMPARISONS = {
    'en': ('Compare {topic}', 'Can you compare {topic}', 'Please compare {topic}'),
    'ko': ('{topic}을 비교해 줘', '{topic}를 비교해 줘', '{topic}을 비교해줘', '{topic}를 비교해줘', '{topic}을 비교해 주세요', '{topic}를 비교해 주세요'),
    'ja': ('{topic}を比較してください',), 'zh': ('请比较{topic}',),
    'de': ('Vergleiche {topic}',), 'es': ('Compara {topic}',), 'fr': ('Compare {topic}',),
    'pt': ('Compare {topic}',), 'ru': ('Сравни {topic}',), 'ar': ('قارن {topic}',),
    'hi': ('{topic} की तुलना करें',), 'it': ('Confronta {topic}',),
}


def grammar(language_tag, action_id, scoped):
    code = language_tag.lower().split('-')[0]
    language = LANGUAGES.get(code)
    if language is None:
        return None
    verbs = COMPARISONS[code] if action_id == 'compare_chart_groups' else tuple(
        pattern for pattern in language.unscoped if pattern not in COMPARISONS[code])
    topics = language.topics[ACTIONS.index(action_id)].split('|')
    return {'locale':code, 'action':action_id, 'request_forms':verbs, 'topic_options':topics,
            'target_forms':language.scoped if scoped else ()}


def matches(text, forms, label):
    def escaped(value):
        return re.escape(value).replace('\\ ', r' +')

    topic = '(?:' + '|'.join(escaped(variant) for variant in forms['topic_options']) + ')'
    if label is not None:
        # Allow case variation in surrounding prose, while matching the actual
        # stored label exactly, including its script, case and whitespace.
        target = '(?-i:' + re.escape(label) + ')'
        topic = '(?:' + '|'.join(escaped(form).replace(r'\{topic\}', topic).replace(r'\{target\}', target)
                               for form in forms['target_forms']) + ')'
    pattern = ('(?:' + '|'.join(escaped(form).replace(r'\{topic\}', topic) for form in forms['request_forms'])
               + ')[' + re.escape(TERMINAL_PUNCTUATION) + ']?')
    return re.fullmatch(pattern, text, re.IGNORECASE) is not None


# Lexical anchors let the model reorder and paraphrase without licensing extra
# nouns, assertions, or operations. Keywords are matched in the surrounding
# sentence, after removing the opaque target marker.
REQUEST_WORDS = {
    'en': 'check|explain|show|review|understand|tell|describe|inspect|interpret|summarize|look at|how many|what is|what are|which',
    'ko': '확인|설명|보여|알려|살펴|정리|해석|파악|몇 개|어떤|무엇',
    'ja': '確認|教えて|説明|見せて|解釈|調べ|知りたい|いくつ|どの',
    'zh': '查看|检查|解释|显示|说明|统计|了解|有哪些|有多少|是什么',
    'de': 'prüfe|prüfen|erkläre|erklären|zeige|zeigen|verstehen|beschreibe|beschreiben|wie viele|welche',
    'es': 'revisa|revisar|explica|explicar|muéstrame|mostrar|consulta|comprueba|comprender|cuántos|qué',
    'fr': 'vérifie|vérifier|explique|expliquer|montre|montrer|comprendre|décris|décrire|combien|quels',
    'pt': 'verifique|verificar|explique|explicar|mostre|mostrar|entender|descreva|quais|quantos',
    'ru': 'проверь|проверить|объясни|объяснить|покажи|показать|понять|расскажи|сколько|какие',
    'ar': 'تحقق|اشرح|شرح|أظهر|أفهم|أخبرني|ما هي|كم',
    'hi': 'जाँच|समझाइए|दिखाइए|समझा|बताइए|जानना|क्या|कितने',
    'it': 'controlla|controllare|spiega|spiegare|mostrami|mostrare|capire|descrivi|quanti|quali',
}

COMPARISON_WORDS = {
    'en':'compare|comparison', 'ko':'비교', 'ja':'比較', 'zh':'比较|对比', 'de':'vergleiche|vergleichen',
    'es':'compara|comparar', 'fr':'compare|comparer', 'pt':'compare|comparar', 'ru':'сравни|сравнить',
    'ar':'قارن|مقارنة', 'hi':'तुलना', 'it':'confronta|confrontare',
}

CONNECTORS = {
    'en':'a an the this current selected from in is are was were for on to of there be being as using currently about both their its I you can could would me please see how many which what why and each within exist available',
    'ko':'은 는 이 가 에 에서 을 를 의 로 으로 에 대해 이 열 컬럼 항목 현재 선택한 어떤 어떻게 무엇인지 무엇 볼 수 있을까 있는지 있는 얼마나 몇 개 개인지 개나 되는지 확인해줄래 확인해 줄래 설명해줄래 보여줄래 알려줄래 살펴줄래 살펴봐줄래 해석해줄래 대신 거야 돼요 좀 한 번 따로 각각 함께 포함해서 기준으로 줘 주세요 주시겠어요',
    'ja':'この|現在の|選んだ|について|列|で|に|は|が|の|と|を|における|どのように|その|それぞれ|はいくつ|ですか|でしょうか|ください|ほしい|たい|見たい|わかりますか|も|て|示して|ありますか|です',
    'zh':'当前|所选|这|该|列|在|中|的|和|里|各|分别|请|你|我|能|能否|可以|帮忙|帮我|一下|吗|如何|是|什么|哪些|有|多少|能看一下|看看|能告诉我|的原因',
    'de':'ein eine der die das den dem des in im ist sind für auf aus von zu über mit mir du kann kannst bitte sehen anzahl wie viele welche was warum und aktuell ausgewählt spalte',
    'es':'el la los las un una de del en para sobre con por me tú es son hay está están qué cómo cuál cuáles cuántos por favor y usar ver puede puedes podría actual seleccionado columna',
    'fr':'le la les un une des de du en pour à dans avec sur me moi tu vous peux peut pourrais pourrait est sont a t il quels quelles combien que quel comment pourquoi et chaque actuel sélectionné colonne',
    'pt':'o a os as uma um de da do das dos em no na para sobre com me eu você pode poderia é são está estão há como qual quais quantos e cada atual selecionado coluna',
    'ru':'по для о об на в из с со у мне ты можете можешь пожалуйста это этот текущий выбранный что как какие сколько почему и есть можно ли также столбец столбца',
    'ar':'في من عن ما ماذا لماذا كيف هل كم هذه هذا هذاك لي أنا يمكنك هل يمكن أن و مع على داخل الموجودة المحددة الحالي الحالية عمود العمود',
    'hi':'का की के को में पर से इस यह वाले वाली कितना कितने कितनी क्या कौन कैसे क्यों और कृपया मेरी मुझे दिखा बता सकता सकते हैं कर दें करें चाहिए कॉलम मौजूदा चुना',
    'it':'il lo la i gli le un una di del della dei in nella nel per da con su mi puoi puoi potresti è sono c ci quali quale quanti quante come perché e ogni selezionato corrente colonna',
}

PARAPHRASES = {
    'en': {'inspect_missing_values':'incomplete values|null values|values are missing|missing',
           'inspect_column_distribution':'how the values are spread',
           'explain_analysis_failure':'what caused the analysis to fail',
           'compare_chart_groups':'the differences between the displayed groups'},
    'ko': {'inspect_missing_values':'누락값|누락된 값|빈 값|비어 있는 값|결측값|결측치|빠진 값|빠져 있는 값|비어 있는지|누락됐는지|누락되었는지',
           'inspect_column_distribution':'값이 어떻게 퍼져 있는지|분포가 어떤지|어떤 분포인지|값의 분포',
           'describe_column':'어떤 자료형인지|자료형|데이터 타입|어떤 타입인지|어떤 형식인지',
           'explain_analysis_failure':'왜 실패했는지|왜 실패한 건지|어떤 이유로 실패했는지|실패 사유',
           'check_analysis_inputs':'사용한 입력 조건|필요한 입력 요건|어떤 입력값을 사용했는지',
           'interpret_analysis_result':'결과가 어떤 의미인지|이 결과의 의미|결과 해석',
           'check_analysis_assumptions':'어떤 가정이 필요한지|어떤 전제가 있는지|분석 가정',
           'interpret_chart':'차트가 어떤 의미인지|이 차트가 보여 주는 내용|차트 집계 해석',
           'compare_chart_groups':'보이는 그룹 사이의 차이|표시된 그룹의 차이|그룹별 차이',
           'explain_chart_filters':'어떤 필터가 적용됐는지|필터가 어떻게 적용됐는지|어떤 필터가 걸려 있는지'},
    'ja': {'inspect_missing_values':'欠けている値|値の欠損|空の値', 'interpret_chart':'グラフが示す内容'},
    'zh': {'inspect_missing_values':'缺少的值|空值', 'interpret_chart':'图表显示的内容'},
}

KOREAN_PARTICLES = ('으로는', '에서는', '인가요', '인지', '까지', '에서', '에게', '으로', '부터', '이가', '의', '을', '를', '은', '는', '가', '이', '로', '도', '에', '과', '와', '만')


def _words(value):
    # Unicode combining marks are part of words in Hindi and Arabic.
    plain = ''.join(char if unicodedata.category(char)[0] in 'LM' else ' ' for char in value.casefold())
    return plain.split()


def _has_phrase(words, phrase):
    parts = phrase if isinstance(phrase, list) else _words(phrase)
    return bool(parts) and any(words[index:index + len(parts)] == parts for index in range(len(words) - len(parts) + 1))


def _segmentable(text, terms):
    ends = {0}
    for index in range(len(text)):
        if index in ends:
            ends.update(index + len(term) for term in terms if text.startswith(term, index))
    return len(text) in ends


def _free_match(text, forms):
    code = forms['locale']
    action = forms['action']
    value = text.strip(TERMINAL_PUNCTUATION + '¿')
    if not value or any(not part.isspace() and part not in "-–’'" and
                        unicodedata.category(part)[0] not in 'LM' for part in value):
        return False
    topics = forms['topic_options'] + PARAPHRASES.get(code, {}).get(action, '').split('|')
    topics = [topic for topic in topics if topic]
    comparison = action == 'compare_chart_groups'
    verbs = (COMPARISON_WORDS if comparison else REQUEST_WORDS)[code].split('|')
    comparisons = COMPARISON_WORDS[code].split('|')
    connector_terms = CONNECTORS[code].split('|' if code in {'ja','zh'} else ' ')
    samples = [sample.replace('{topic}', '').replace('{target}', '') for sample in (*forms['request_forms'], *forms['target_forms'])]
    terms = topics + verbs + connector_terms + samples
    if code in {'ja','zh'}:
        value = ''.join(_words(value))
        if not (any(topic in value for topic in topics) and any(verb in value for verb in verbs)):
            return False
        if not comparison and any(verb in value for verb in comparisons):
            return False
        return _segmentable(value, {''.join(_words(term)) for term in terms if _words(term)})

    words = _words(value)
    if code == 'en' and any(word == 'many' and (index == 0 or words[index - 1] != 'how')
                            for index, word in enumerate(words)):
        return False
    allowed = {word for term in terms for word in _words(term)}
    canonical = words
    if code == 'ko':
        canonical = [word if word in allowed else next((word[:-len(particle)] for particle in KOREAN_PARTICLES
                     if word.endswith(particle) and word[:-len(particle)] in allowed), word) for word in words]
        # Entry particles can immediately follow a target marker. A verb stem
        # handles common polite conjugations without expanding the noun set.
        if not all(word in allowed or any(word.startswith(verb) and len(word) <= len(verb) + 6
                                         for verb in verbs if len(verb) >= 2 and ' ' not in verb)
                   for word in canonical):
            return False
        has_topic = any(_has_phrase(canonical, topic) or _has_phrase(words, topic) for topic in topics)
        has_verb = any(_has_phrase(words, verb) or any(word.startswith(verb) for word in words) for verb in verbs)
        return has_topic and has_verb and (comparison or not any(word.startswith('비교') for word in words))
    if not all(word in allowed for word in words):
        return False
    return (any(_has_phrase(words, topic) for topic in topics) and any(_has_phrase(words, verb) for verb in verbs)
            and (comparison or not any(_has_phrase(words, verb) for verb in comparisons)))


def verifies(text, forms, target):
    if target is not None and text.count(target) != 1:
        return False
    if matches(text, forms, target):
        return True
    surrounding = text.replace(target, ' ') if target is not None else text
    return _free_match(surrounding, forms)
