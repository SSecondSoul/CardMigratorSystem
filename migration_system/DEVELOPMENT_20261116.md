# 模块化系统开发记录 2026 年 11 月 16 日

## 2026 年 12 月 9 日：拥有者修复独立打包、真实静态入口及自动接线

本轮继续修复真实生成中的 watch、共享数组事务、首次 prop 初始化和回调接收者问题；没有数据库修改或新模型调用。完整运行时、AST 计划、重入及契约检查已移入 `engine/migration_pipeline/utils/owners/`，运行时不导入 `experiment_runs` 或仓库外部文件。产物仍导出原生 San，模型原始响应和历史产物不覆盖，没有改成 Source→San 整组件规则生成。

完整产物验证会逆投影并重新生成拥有者运行时，核对整个 SFC，而不是相信标记。独立初始化分析仍检查首次 props、纯工厂和克隆方式；watch／事务替代契约只消解同一 Source、同一拥有者、同一字段／方法的已证明义务。错误工厂、未知作用域、篡改运行时和无关嵌套写回继续失败。真实静态入口及独立打包回归 `owned_static_contracts_header_scope_closed` 为 **9/9 通过**。TaskManager 的实际静态检查约 35 秒；通过已核对的可信库声明范围避免把内部实现重复当成业务方法分析，没有增加检查超时。

浏览器双端改为并发准备、同一原生挂载时点，避免顺序启动让实时日志先天相差数秒。Date／定时器未替换，原始截图、DOM 和差异保留；候选门也绑定该取证策略。`concurrent_native_capture_initial` **27/27**；打包候选的编译、结构和视觉已通过，但该次静态遗留错误保留于原收据，没有追溯改写。

新增正常修复入口 `normalize_owned`，只处理已有模型产物并给出候选，仍需经过完整评估及原候选门。首次自动接线专项 `owned_automatic_entry_initial` **12/12 通过**，但完整端到端取证暴露 TaskManager 的 key 模板转换晚于运行时证明，导致证明失效并被拒绝（结构／编译通过、静态／视觉失败）；MonitoringDashboard 同次配置检查通过。初次端到端收据保留于 `owned_automatic_entry_production_eval_initial`。

现已将拥有者完整再生成移到 key／样式输出之后。`owned_automatic_entry_production_eval_emission_closed` 两个实际组件的默认配置检查均通过，但新增交互联合回归 `owned_automatic_entry_emission_closed` 为 **16 项、2 项失败**，不计为准入：MonitoringDashboard 原始 DOM 仅 class 顺序不同（`active period-btn`／`period-btn active`），TaskManager 打开设置时同步间隔的真实 select 值为 `0` 而 Source 为 `60`。失败收据保留，初始截图通过没有被用于替代交互验证。

修复已复用现有 class 及拥有者原生列表实现：有限 class 分支按 Source 静态／动态属性的词法顺序输出，不放宽 CSS／DOM 观察策略；单向原生 select 仅在 Source／Target 拥有者、绑定路径和完整静态 option 序列均匹配时，在 options 挂载或更新后赋予原生 DOM value。空值／字符串转换仍使用原生规则，不改 Source 或事件输入；动态 option、不同值列表及不同字段不获该证明。拥有者修复也不再给没有 watch／事务／select 义务的组件无条件添加运行时。

`owned_native_select_class_order_initial` **7/7 通过**，包含双向属性顺序、根 select、非首项数值、更新及错误输入反例。之后冻结同一 core，启动 `owned_automatic_complete_regression`（**194 模块、1,050 用例，分四组顺序执行**）和 `owned_automatic_final_full_corpus`（**68 项、浏览器与真实候选门**）。目前尚无完整终态，不把正在运行的验证计为通过。此前全量冻结回放为 **65/68**、原有通过 **51/51 保持**；新的通过数以完整收据为准。下一批真实 70 项尚未启动，代表性交互的原批 `not_run` 状态不改写。

上述首次全量验证随后发现接入冲突：没有 watch／select 义务的纯数组事务，已由旧规则形成完整关闭证明，仍被新拥有者重写，破坏了旧事务证明的表示。独立复现确认了该失败，没有修改旧测试期望。停止时的 **24 项回放为部分结果，不是全量结果**；两组进程已明确终止，停止原因分别追加在原目录 `operator_stop.json`，原日志和完成项保留，不拼接到下一版。

拥有者提案现先检查已有完整数组事务证明：同一方法的完整 Source 投影、父作用域和未改记录元素均已证明且没有未解决义务时保留原代码；watch／select 或尚未解决的事务仍走各自证明及真实候选门。关联 **14/14** 通过。还补充了被忽略 `s-class` 的有限／递归路径反例，原实现确有相同属性合并顺序缺陷；两条路径统一按 Source 属性顺序输出，只有完整旧生成辅助函数、调用参数和位置都匹配时才允许升级，篡改函数不获修复豁免。

最新 `owned_transaction_class_composition_closed` **38/38 通过**，包括原数组事务测试、旧辅助函数重入／升级、两种 class 输出及 select 正反例。独立系统清单 **153 文件**校验通过，无外部根目录运行依赖。此版重新冻结并启动 `owned_automatic_complete_regression_retained_proofs`（**195 模块、1,052 用例，两组并行上限、四个不重叠分组**）和 `owned_automatic_final_full_corpus_retained_proofs`（完整 **68 项**及候选门）。正在运行的计数不作为完成或通过证据；尚未启动下一批模型生成。

## 2026 年 12 月 9 日：挂载捕获校验与生产回调／模板比较接入

已将 `v107_mounted_capture_guard_stage.cjs` 接入挂载完整函数匹配：同名模块变量不再被当成同值。原失败反例及挂载、接收者、数值模型关联回归共 **14/14** 通过，证据为 `mounted_capture_v107_closed`；没有回写此前的失败收据。这不代表整个暂存拥有者运行时已经准入。

另外对 TaskManager／MonitoringDashboard 暂存完整 San 使用原生产评估器执行检查，保留 `owner_assembly_production_inspection_v107_closed`：两者编译运行均通过，但静态及结构均未通过，MonitoringDashboard 视觉也未通过。完整报告仍包含原 watch 契约、模板结构和实际 DOM 差异；TaskManager 暂存脚本导致旧 CSS 作用域证明失效，亦没有豁免。最初取证脚本把 PNG 误交给 JSON 写入函数而停止，该目录保留；修正二进制写入后另立终态目录。

生产修复入口新增 `browser/source-method-receivers.mjs`，只为源码中存在脱离接收者读取、且完整方法可匹配的回调生成原生 San 实例绑定，不从 Source 生成整个组件，不加代理或更改导出。复用原 `target-syntax.mjs` 规范化入口；已有不明 compiled 钩子不覆盖。生产浏览器评估也输出同一分析器的缺失绑定诊断，静态维度因此失败并触发正常修复，避免默认截图正确、尚未 resize 就漏掉该问题。重入检查不重复绑定，原生事件注册与移除使用相同函数。

首版对全部匹配方法绑定范围过大，触发书签／额度组件的旧动态赋值保护，并破坏 Analytics 已有规则组合。对应 23 项关联回归 **1 项失败**；全量离线检查在完成 4 项后主动停止，部分记录原样保留于 `native_receivers_literal_projection_full_corpus`，不是完整 68 项结果。已改为只处理源码里确实被取作函数值使用的方法；普通直接调用及模板事件不新增绑定赋值。当前重新执行相关回归及四项实际失败／保护样本回放，结果须以各目录终态收据为准。

上述重测现已结束：`native_receivers_literal_projection_callback_closed` **25/25** 通过，同版 core 与测试哈希未变；`native_receiver_callback_regression_closed` 四项完整检查中，书签和额度均通过，旧保护保持。TaskManager 模板 TED 为 47/48（97.9167%）、实际 DOM 距离为 0，结构／视觉／编译均通过，静态仍保留 watch／嵌套状态写回失败；MonitoringDashboard 模板 TED 为 56/58（96.5517%），但实际 DOM、视觉及静态仍失败。两个复杂组件不因此计作整体通过，代表性交互仍为未配置。复核及 **5 个实际执行的 Notebook 单元**存放于 `native_callback_and_literal_projection_review`，同时引用原失败回归、停止的部分全量回放和完整暂存评估，不改写旧结果。

模板比较新增对原生 HTML 文本属性的字符串字面量投影：`title`、`alt`、`placeholder`、`role`、`aria-*`／`data-*` 的静态字符串与对应 Vue 字面量绑定按真实值比较；SSM TED 与源码 AST 共用本次解析证据。不求值动态表达式、不覆盖组件 prop、Boolean／value／class／style，错误值、缺失属性和包装层变化继续显示差异。保留原 TED 算法、阈值和原始 DOM，不通过降低阈值制造通过。

本轮未修改数据库、模型预算、历史 Source／San／调用结果，没有模型调用；没有启动下一批真实 70 项，也未宣布剩余问题全部解决。

## 2026 年 12 月 9 日 v105—v107：原生数值输入、方法接收者及挂载队列

继续处理真实迁移行为，没有数据库修复、模型调用、Source 原文件或历史 San 覆盖。原生产入口的 65/68 离线结果与 NotificationCard 源必填 props 缺失分类不变；以下仍是暂存组合能力，尚未用于生产放行。

数值输入转换按匹配到的 Source 模型路径及原生 San 节点来源判定，不因字段名像数字就对全部赋值做转换。只有当前拥有者 DOM 树中的 number input、对应双向 value 绑定、相同路径及实际 DOM value 一致时，才应用 Vue 的隐式数值转换。验证小数、空字符串不变为 0、指数写法、同路径 text 输入及业务字符串赋值；伪造节点、外来节点、非模型调用和不匹配的 Target input 类型不借此获准。新增四个数值测试与旧七项组件组合首次合计 11 项通过，随后将导入的 TestCase 改为模块引用，避免联合回归重复发现同一批旧测试。

方法接收者修复先比较完整 Source／Target 方法体与词法捕获，再给原生 San 实例对应业务方法绑定稳定接收者，不新建公开实例代理、改变组件导出或引入 Vue runtime。实际两个组件全部方法得到对应匹配，包含图表 updateWidth；不明模块捕获、业务体不匹配及 San 原生方法命名空间冲突拒绝绑定。窗口 resize 正反例证明：原未绑定方法会在窗口回调中丢失 this，绑定后重复调用正确，子组件移除后监听不再通知父级。

首次窗口／子挂载测试还暴露原组合方案的真实时序缺陷：子 San attached 在父视图首次提交前同步通知，可能漏掉父更新。匹配完整 Source mounted 与原 Target attached 后，改为拥有者渲染后队列；与本机原生 Vue 核对后，初始完整 DOM 挂载结束时同步执行子先父后的 mounted，回调写入仍进入异步更新队列。父 mounted 读取初始 DOM、默认监听与后续重渲染顺序得到验证；子初始 mounted 抛错时保留已排队更新，不继续偷偷执行父 mounted。正常、异常和原同步行为反例收据保留，不把旧前提不充分的负例隐藏。

最新 `source_bound_owner_v107_joint_closed` 为 **17 模块、89 项一次联合执行，全部通过，core／测试／附加源码哈希未变**，不是把前几轮数字相加。附加窗口、输入和挂载取证由 `record_number_method_mount_v107.py` 记录到 `number_method_mount_v107_review`；生命周期清理、完整模型值协议及产物再生成／重入仍未全部证明。另增 `source_mounted_v107_capture_red` 发现函数体匹配不能证明同名模块常量相等，当前该反例尚需接入捕获校验；89 项不包含这条随后新加的失败用例，不据此声称当前全部已绿或可生产准入。下一批真实 70 项未启动。

## 2026 年 12 月 8 日 v88：随机输入控制与初始化取证时点

v81 的 65/68 全量结果与 643 项回归作为旧版证据原样保留。本轮确认：独立随机数会制造图表差异，500ms 的初始等待还可能落在组件 800ms 异步加载完成前后。先用三个预先指定种子、原始字节输入和 1500ms 观察时点验证，再接入真实评估入口；没有重写 Vue／San 代码、屏蔽时间文本、降低阈值或修改修复预算。

新增 `browser/random-inputs.mjs`。在双端脚本和模板通过受限审查时，于框架启动之后提供相同随机流；种子默认由 Source 字节哈希派生，不由候选代码决定。函数别名、反射、命名空间逃逸等不明情况保留原生随机环境。Date 构造器／原型、真实时钟、原生定时器不替换；原始 DOM、截图及差异全部保留。新策略明确记录实际等待时间（至少 1500ms），不宣称能等待任意异步任务完成。

候选门及默认值恢复见证现在绑定输入策略、随机种子和实际等待时间，防止通过改变评估环境获得接纳；仅语法失败且尚无浏览器观察的父产物保留原有“语法解除后执行完整检查”路径。专项 **22/22** 项通过，包含额外随机调用／错误定时器更新仍产生原始差异、原生 Date 身份和真实点击不变、默认值恢复保护等正反例。

真实生产入口重放剩余三项：`analytics_dashboard` 的配置检查及候选接纳通过；`TaskManager`、`MonitoringDashboard` 仍因 watch／共享记录问题失败，未豁免。三个种子的受控预验证也均使 analytics 通过，但代表性交互仍为 `not_run`。较早 v86 探针使用文本读取归一化了 CRLF，破坏精确 Source 归属证明，因此保留为诊断记录，不作为生产通过证据；v87 已使用原始字节读取。

v88 全量冻结产物回放和同版回归现已完整结束：**66/68 接受产物通过，语法 68/68、静态 66/68，原有 51/51 通过保持；147＋221＋131＋167＝666 项通过，116 个模块**。已核对每个实际执行用例 ID、无跳过、分组不重叠、同一 core 及附加输入指纹；这是四次同版分组执行，不是单次未中断进程。模型调用 **0**、云库访问 **0**，下一批真实 70 项仍未启动。原专项报告不覆盖，完整终态另见 [v88 全量验证](../experiment_runs/generation_repairs_v7_20261201/v88_complete_intermediate_gates_closed/summary.json) 及同目录六个已执行单元的 `review.ipynb`。

## 2026 年 12 月 8 日 v89—v93：剩余监听／共享状态问题的组合验证

生产代码仍为上述 v88；以下均是明确标记不准入的独立验证，不用诊断流程通过给两个失败组件放行。v89 复用已落地 v9 只读 getter，派生正常读取的属性／数组迭代依赖，并用原生 Vue `computed.onTrack` 独立核对实际 TaskManager 筛选、搜索与日期辅助方法；7 项单测与 3 项原生对照通过。

v90 发现并修正独立调度方案中的真实组合问题：San 为避免共享数组重复应用 SPLICE，有时用 SET 传输；不能把这个 SET 当作源数组身份已被替换。分离原始源变更与 San 传输后，新数组在失败后尚未形成的迭代订阅不被提前加入；旧行为负例仍复现。3 项通过，原生故障／恢复三组完整 DOM 取证另存 [依赖与通知验证](../experiment_runs/generation_repairs_v7_20261201/readonly_and_semantic_dependencies_v89_v90_review/summary.json)，五个 Notebook 单元实际执行。

v91 的只读缓存对照另外 **4 项通过**：保留重复读取的对象身份、按实际分支失效、相同元素替换不虚构变化，以及 getter 抛错后保留旧缓存并更新已读取依赖。实际 `filteredTasks` 的调用次数、结果和身份与原生 Vue 一致，见 [缓存验证](../experiment_runs/generation_repairs_v7_20261201/readonly_cache_v91_review/summary.json) 与五个已执行单元的 Notebook；这四项不冒充已包含在 666 项内。

v92 进一步复现“较晚子 watch 抛错，但父视图此前已经更新”的时序：不能先清空所有 watch 再统一更新所有视图。基于原生 San 实例的按 owner 优先级调度、重复更新合并和旧行为负例 **3 项通过**。该兼容性实验涉及实例级内部更新接口，尚不是完整生命周期／computed 准入证明。v93 直接复用现有只读渲染方法 DAG，避免新建整套 Source 组件编译器；实际 `getTaskCount` 五种筛选的结果及依赖与原生 Vue 相同，纯度／递归／作用域反例和注册子组件路线共 **4 项通过**。七项同样属于额外专项，完整取证与 Notebook 保存在 `owner_order_and_render_methods_v92_v93_review`。

剩余工作是以实际对象／数组身份连接缓存、视图与默认异步 watch，闭合 TaskForm 浅监听、父子属性传递、图表挂载／resize 以及完整 San 产物再生成证明。当前并未修改这两项的失败结论，也未恢复整份评估追加或机械重发全部 SSM。

## 2026 年 12 月 8 日 v94—v97：对象身份、缓存与原生更新的实际组合

生产实现仍是 v88，两个完整组件的失败结论未变；本节不是新一轮模型生成，也没有修改数据库、原始 Vue／历史 San 产物或放宽诊断。补齐并组合了实际对象身份订阅、惰性计算属性缓存、按 owner 优先级的默认异步监听和实例级原生 San 更新能力。实现与测试暂存于 `experiment_runs/v94_*` 至 `v97_*`，尚未接入生产准入。

当前同一生产 core 与附加源码指纹下，**6 个模块、29 项组合测试全部通过**，证据为 `owner_readonly_graph_v97_native_accessor_closed`。覆盖失败后保留旧对象订阅、对象替换与内部写入的区别、浅 prop 与父级响应式记录的混合、相同数组元素／稀疏空位不虚构通知、共享数组不被原生属性传递重复插入，以及循环动态索引仍由 San 在原 callee 作用域求值。计算属性保留惰性求值、缓存对象身份、分支依赖和嵌套 getter 抛错后的恢复，不通过提前读取所有字段扩大刷新范围。

原生 UI 对照还覆盖父监听失败后子表单不提前复位、子更新不能偷偷发布父条件分支，以及较晚子监听失败不能撤销已提交父视图。同一 owner 的多个 pre watcher 保留实际入队顺序。新增故障用例纠正了暂存方案中的 `oldValue` 时点：本机原生 Vue 在调用 handler 前更新旧值，即使 handler 随后抛错；不能依赖记忆将它实现成“成功后才更新”。修复前收据均保留。

真实 `TaskManager.filteredTasks`、`MonitoringDashboard` 父计算属性，以及图表／请求统计子组件九个 getter 均有原生对照。新的 getter oracle 使用原生 Options 实例，避免在普通 reactive 对象上人为加 computed getter 时把其新数组再代理一层。子组件的完整只读图证明复用原 v16／v81 检查，保留辅助方法和 map 投影指纹反例；没有用组件名白名单放行。实际 `gradientId` 由颜色生成，不是随机 getter，没有为它引入额外熵补偿。

完整取证入口为 [本轮组合验证](../experiment_runs/generation_repairs_v7_20261201/identity_cache_native_owners_v94_v97_review/summary.json)，同目录 `review.ipynb` 由记录脚本执行并封存。29 项是额外专项，不冒充已包含在 666 项生产回归内。模型调用 **0**，云库访问 **0**，下一批真实 70 项未启动。

剩余必须完成的工作没有缩小：从真实 Source／Target 自动闭合全部模板辅助方法、所有写入点、父子 model／prop、挂载／resize 及生命周期，再实现完整 San 产物的再生成／重入证明，才可接入生产、复验全量并冻结 Worker。当前手工可信夹具中的 runtime 配置不是要求用户额外提供的组件专用参数，也不能替代上述源码证明。

## 2026 年 12 月 8 日 v98—v103：自动读取／写入计划与原生组件组合

本轮不修改数据库、历史 Vue／模型 San 产物，不调用模型。生产读取入口只修正一处真实漏报：当前 Puppeteer 的 `console.warn` 类型为 `warn`，原评估器仅接收 `warning`／`error`，导致警告漏记。现在兼容两种警告类型，并用真实浏览器验证顺序、重复消息保留以及与 pageerror 的区分；阈值和修复预算未改变。此变化可能揭示此前未采集的警告，因此另行启动 `console_capture_v102_full_known_corpus` 全量离线回放，不能直接把旧 v88 的 66/68 当作修改后同版结论。

自动读取计划从 Source 模板、计算属性和已验证的 Target 私有渲染方法图派生，不要求用户填写监听字段。实际覆盖 TaskManager 的 6 个、MonitoringDashboard 的 8 个组件定义，共 **14 个定义**，不是运行时实例数。隐藏辅助方法读取在实际原生渲染时加入同一依赖帧，不额外执行一次方法；隐藏分支也不会因合成通知而提前刷新计算属性。复用已有只读图检查，不新增完整 Source→San 组件编译器。

写入修复按完整方法体而非组件名匹配。对模型把原地数组／对象写入改成复制替换的情况，先构造逆向修复提案，再与完整 Source 方法做绑定归一化比较；只有匹配才生成拥有者写入通知。已覆盖任务编辑、完成状态、评论、重排、设置、标签选择、通知关闭、图表宽度、告警和统计初始化等真实方法。计数器前置更新保留求值顺序；已明确匹配的尾部计时器回调可恢复原 Source 的 async／await 完成契约。参数对象与普通局部副本不自动冒充自有响应式记录，额外业务效果、捕获逃逸、错误延迟、全局遮蔽和导出重绑定仍拒绝。

原生列表兼容性保留提交时的 key 与原生子实例，不重新读取已经被修改的旧 key，也不把移动行直接销毁重建。组合测试涵盖数值／字符串 key 区分、索引 key、无 key 的位置语义、子组件草稿随重排保留及换 key 时仅重建对应行。当前只证明原生单元素根等已验证形状，不借此宣称 fragments、transition 或全部生命周期均等价。

当前 **12 个模块、64 项同版联合测试全部通过**，收据为 `source_bound_owner_v102_joint_closed`；另有 `source_watch_callbacks_v103_root_scope` **4 项通过**，不能混称为同一次 68 项测试。五个额外浏览器流程与实际两组件的自动读取／写入计划记录到 `source_bound_v102_review_closed` 及六个实际执行单元的 Notebook。第一次记录因 Windows 长路径限制中止，原部分目录保留；新版只缩短取证路径，记录脚本修订与原测试绑定分开说明，不重写旧收据。

这些能力仍在 `experiment_runs` 中组合验证，尚未被真实生产调度器导入，也不用于删除两个组件的失败诊断。实际组合候选明确标记 `DIAGNOSTIC_ONLY_UNPROVEN.san`：Source watch、完整生命周期、model／prop 与整件产物重入还未全部闭合。首次监听计划匹配了 MonitoringDashboard 的 settings 回调及传递方法，并验证 TaskForm 旧原生监听注册的完整 payload；TaskManager 的 settings 传递链曾因 autoSync 的 await／then 形状差异保留诊断。随后加入完整 awaited promise／回调余体匹配才恢复该 async 契约，新的 `source_watch_callbacks_v103_async_completion` **16 项通过**（12 项写入／完成契约、4 项监听计划），两组件默认监听的回调与传递方法均得到源码匹配；这不是前述 64 项同次运行，也不是整件迁移放行。下一步继续组合监听、补齐生命周期／model／整件产物重入，再接入生产、全量复验、核对 Worker 版本并启动下一批真实 70 项；目前下一批仍未启动。

随后完成 v104 组合：默认深／浅监听回调进入同一拥有者调度；Source／Target 双向绑定只授权匹配到的具体自有路径，不开放整个 formData／localSettings 对象。实际各取得 5 条嵌套表单路径。MonitoringDashboard 还发现真实生成缺陷：两个布尔复选框把双向绑定放在 value 而非 checked。暂存提案沿 Source 默认值和注册父子 props 关系得到布尔默认形状见证，修正对应属性；数组／未知外部值不借此放行，完整值语义仍标记未证明。

`source_bound_owner_v104_source_prop_arrays` **27 项通过**；之后重新执行包含旧身份／缓存／只读／列表反例的 **14 模块、76 项联合回归，全部通过且 core、测试、附加源码哈希未变**，收据为 `source_bound_owner_v104_joint_closed`。这 76 项是一次新的联合执行，不把之前的 64／16／27 相加冒充单次执行。真实 TaskManager 完成状态与统计更新、设置与任务描述输入、MonitoringDashboard 复选框取消／再次勾选／保存三组观察重新执行并保留原始 DOM、表单状态与截图，见 `actual_watch_model_v104_review` 和五个已执行单元的 Notebook；比较的是这些明确观察，不是整组件任意功能等价。

更新警告采集后的全量生产入口回放也已结束：`console_capture_v102_full_known_corpus` **语法 68/68、静态 66/68、配置检查与候选接纳 65/68，原有 51/51 通过保持**。新增未通过项 NotificationCard 的 Vue 必填 title／message 未提供，源基准阻断，但 Target 静态／编译／结构／视觉均通过；原请求与 Vue 不改，不把它混入生成缺陷或隐藏警告。生产中的 TaskManager、MonitoringDashboard 原失败仍保留。当前暂存修复尚未导入生产；数值输入／选择值类型、resize／销毁、完整产物再生成／重入及后续生产全量门仍待完成。模型调用、云库访问和下一批真实 70 项启动均为 **0**。

## 2026 年 12 月 1 日 执行中数据库故障处理

用户日志记录到图节点状态更新先发生 2013，图与 Worker 错误登记随后重连发生 2003，心跳同时超时。修复前冻结 `topology_editor` 的 30 个已登记文件、3 次已返回调用及该任务的图检查点。状态更新改成一条主键 UPDATE；数据库异常在模型收据登记、图执行和 Worker 层均不再触发重复错误写入，原异常与本地诊断保留。

19 项新增测试通过，冻结旧处理函数的 5 项同边界断言全部失败；当前 16 模块、256 项关联回归全部通过。云库仅对不存在的任务 ID 验证 UPDATE／404，不修改任务、调用记录或表结构。4 个 Notebook 核对单元实际执行。没有真实模型调用，原 66 项收集结果和 50 项通过不改写；旧任务尚未获新版恢复准入，不能盲目重启或改旧 binding。详见 [修复与恢复边界](docs/EXECUTION_DATABASE_RECOVERY_V3.md)。

## 2026 年 12 月 1 日 主线程只读轮询与异常清理

最新用户诊断链显示主线程读取任务时发生 MySQL 2013／TimeoutError，之后释放锁失败掩盖原异常。轮询改为独立只读任务 ID 查询，仅断线读允许有限重查；业务锁保留，写入与模型调用不重试。清理失效连接不再重新连接释放旧锁，也不覆盖原执行／提交错误。

17 模块、261 项关联测试最终通过；首次两项交接文档指纹断言失败保留，刷新旧心跳源码哈希后原测试复验通过，SQL 不变。云库独立会话真实超时验证保留 2013，后续新连接查询成功，没有模型调用或业务行修改。原 62 项结果及旧 hb1 空准备批次不覆盖，剩余 8 项另立 hb2 准备版本。详见 [只读轮询修复记录](docs/WORKER_POLL_RECOVERY_V2.md)；旧 531 项完整回归属于下节心跳版本。

## 2026 年 12 月 1 日 心跳与业务事务锁解耦

诊断版 Worker 记录到后台心跳 `mysql_transaction_lock_unavailable`，随后主循环因 `migration_heartbeat_failed` 退出。修改仅涉及心跳持久化、心跳策略及领取任务前的健康检查，业务串行事务和迁移质量判断不变。新增 21 项专项测试，以及 84 模块、531 项完整关联回归全部通过；原 81 个模块的测试文件未改。云库隔离锁验证确认原锁路径等待约 5.172 秒失败时，独立心跳仍能约 0.031 秒内提交，未调用模型或修改表结构。详见 [修复记录](docs/HEARTBEAT_RECOVERY_V1.md)。

原 v6 的 62 项结果和协议保留，47 项通过、14 项未通过、1 项待复核；未知调用不重发。剩余 8 项使用基础设施修复版单独封存，后续按同源覆盖关系关联、分版本统计，不能表述为同一冻结版本完整跑完 70 项。

## 2026 年 11 月 30 日 完整回归与历史保护核查

参数守卫补充前指纹的 80 模块 465 项完整关联回归全部通过，仓库外独立运行通过；独立运行使用录制模型响应替身，没有付费调用。124 份历史产物的完整当前质量及强制规范化检查收齐：123 份经闭环通过，没有新增规范化回退，4285 个历史文件保持不变。

最后一份 v1 MilestoneTimeline 在借用和复制之间有参数提前返回守卫，属于同类数组事务的证明缺口，不是无效 Vue。隔离暂存补充已通过 13 项兼容测试，并对原产物与初始化修复后产物作精确证明，均未修改字节。额外引用、副作用、错误守卫／索引／提交仍拒绝。

补充前版本的 70 项冻结回放已收齐，离线通过 55/70，原真实通过的 49 项无回退，3028 个历史文件保持不变。随后按暂存模块相同字节整合守卫证明，生产路径 3 项专项通过。

最终候选的 81 模块 468 项完整回归全部通过；124 份历史产物直接通过 118 份，经当前有界闭环后 124/124 通过，强制规范化 44 份、无新增回退，4285 个历史文件不变。仓库外独立运行也已通过，包含前后端、下载、真实 SSM 和实际 LangGraph；模型为录制响应替身、实际调用为 0。证据分别为 `docs/verification/2026-11-30_full_v20_guard/`、`experiment_runs/historical_controls_v20_guard_20261130/` 和 `var/refactor-verification/20261130_v20_guard.json`。最终同版 70 项冻结回放完成，离线通过 55/70、原 49 项无回退；封存哈希及当前实现匹配通过。真实 v6 已通过准入核验并启动，进度见 [实时汇总](../experiment_runs/real_system_experiment70_v6_20261130/summary.json)。本轮曾在第五项运行中因 MySQL 锁释放异常停止批次控制进程，原第五项随后通过；补收结果、校验前五项的 153 个导出文件后，用户重启匹配 Worker，从第六项恢复。运行期间代码与协议不变，异常记录保留，不把基础设施中断归为组件质量失败。v5 已完成 70 项，保留 MonitoringDashboard 待复核，不重发未知调用。

## 2026 年 11 月 29 日 源选项有效定义对齐

v19 完整关联测试 77 模块 450 项全部通过；70 项冻结回放离线通过 55 项，原真实通过的 49 项无回退。此结果按原指纹保留，不替换真实 v5 的 49/70。

TodoList 暴露旧 SSM 提取器按首个匹配读取重复 `methods`，与 JavaScript 最后定义生效的规则不一致。已修正提取，并在源静态检查中投影无创建副作用的有效选项；不修改 Vue 或生成 `.san`，不放宽 San 重复选项检查。70 源码差分仅 TodoList 变化，原始块均保留。提取和校验专项分别 5/5 通过；该指纹完整回归 460 项及仓库外独立运行通过。初次完整回归的复用数量断言及修正记录保留，未删除行为断言。

124 份历史产物当前闭环通过 122 份，强制规范化无新增回退；剩余两份旧 MilestoneTimeline 暴露单次借用后复制数组的证明缺口。通用证明已补齐并通过 5 项正反例、DOM 及固定可信夹具事件负载检查；正确目标保持原字节。当前最终指纹的 465 项完整回归与 124 份历史保护复测已启动。阶段 Notebook 为 `experiment_runs/source_options_v20_review_20261129/analysis.ipynb`，两个代码单元实际执行；真实 v6 未提交。

## 2026 年 11 月 29 日 模板字面量和原生保真修复

上一中间版本 396 项关联测试和 70 项冻结回放已完成，后者离线通过 51 项，原真实通过的 49 项无回退。后续字面量边界映射、引号分层、组件注册标签及共享 Prompt v9 已通过同版 44 项专项和仓库外独立运行；独立运行使用录制响应替身，不是真实模型通过率。

首组原生增量的 13 项专项通过；8 项中间指纹回放为 2 项通过，另外 6 项仍失败。原完整回归在 18 模块 187 项后主动中止，保留 1 条旧 class 文本布局断言失败，不把未执行模块记为通过，未停止 API／Worker。

随后补齐 checked 真值／默认属性反映、只读 computed 条件 class、动态 key／不透明指令边界和全局／回调捕获反例。AST 抽象命名空间仅用于证明，不进入导出 San 组件。共享 Prompt v10 增加根节点／分支归属和原生绑定要求，仍为完整 SSM＋模型生成，不放宽预算、阈值和候选门。旧 class 文本断言改为完整源类名／条件证明；当前同指纹 95 项组合测试及 6 项冻结回放全通过。77 模块 450 项完整关联回归和全 70 项离线回放已启动，历史通过的强制规范化后质量保护和独立运行仍须完成。Notebook 的 3 个单元在 `experiment_runs/native_v19_coordinated_review_20261129/analysis.ipynb` 已执行；未提交真实 v6。详见 [当前进展与证据](docs/GENERAL_REPAIRS_V18.md)。

## 2026-11-28 v18 问题冻结与第一组修复

后续进展：模板同归属方法接收者与源空修饰事件补齐、三个新暴露诊断的 SSM 分类，以及唯一完整原生子树移回源父节点已实施。当前同版 21 项专项通过，包含真实浏览器更新及隐藏区块显示后的 DOM／样式检查；初次结构测试的两处断言错误及失败结果保留。SchemaMappingWorkbench 冻结失败产物经原接受门后完整离线通过，TaskManager 只解除语法阻断，仍有后续语义问题。阶段 Notebook 为 `experiment_runs/v18_followup_review_20261128/analysis.ipynb`，两个单元实际执行。同版完整关联测试与 v5 全 70 项冻结重放已启动，未完成前不宣称整体回归通过，也不提交真实 v6。

真实 v5 全 70 项、21 项遗留和 32 类诊断已封存；历史 v1 至 v5 同源通过对照扩展为 52 个组件、124 份产物，包含最近两版未通过但更早通过的 MilestoneTimeline，不混算版本或补写部分批次。第一组为修复 SSM 证据选择的已知错误分类，以及源 class 对象与目标整串条件分支的精确证明。5＋3 项专项 RED／GREEN、真实浏览器两状态及既有 31 项关联回归通过；不将其冒充新指纹下完整 375 项。

MediaReviewStudio 冻结产物未改字节即通过完整离线评估；SchemaMappingWorkbench 真实区块移位仍失败。18 项语义路径的离线上下文重构由 2,012,406 降为 1,813,890 字符，另 3 项走语法路径；不声称 Token／费用节省或超时已消除，未知调用不重试。第一组阶段 Notebook 已在 `experiment_runs/v18_first_repair_review_20261128/analysis.ipynb` 生成，两个代码单元通过本地 Python AST 执行。完整测试、其余语法／状态／结构修复、历史对照重放、完整 Notebook 汇总及下一轮真实 70 项仍需继续。详见 [v18 进展](docs/GENERAL_REPAIRS_V18.md)。

## 2026-11-28 后续 v17 完整同版回归与真实 v5 完成

围绕真实 v4 全部 70 项，复用源证明语义规则、浏览器语法入口和原候选门，补模板事件操作数、条件 class、线性数组重排、错误简写属性、原生双向绑定引号、字面值事件、压缩 methods 包装、业务 initData 包装及纯默认值恢复判断。另修正源 watcher 回调归属和闭合私有定时器句柄判定，不承诺任意公开键、任意 watcher 调度或未知运行时扩展。共享生成／修复约束为 v8，生成仍为完整 SSM＋模型，无整体规则生成。59 模块 365 项完整关联回归、1 模块 10 项旧契约补充正反例及仓库外独立运行通过；旧 352 项中的一条版本断言失败证据保留，未混记为通过。

当前同版 70 项完整离线回放为 50 通过、20 未通过，新增 AttendanceRoster 与 SupportTicketConsole，原 48 个通过项无回退、无回放环境异常。原真实结果仍为 48/70，两个运行异常与 MonitoringDashboard 未知响应均保留。报告和三个实际执行单元的 Notebook 在 `experiment_runs/v4_parents_v17_scoped_review_20261128/`，44 类诊断台账包含原始 29 类及解阻后新诊断，不当作人工缺陷计数。下一轮 v5 已冻结同样的 70 份源码、217 个实现文件和运行脚本，预算、阈值、分层及 few-shot 排除规则未变；完成启动前核验后，于 2026-11-28 13:13（北京时间）确认匹配 Worker 在线并启动真实模型回归。启动证据为批次目录的 `launch-verification.json`，实时计数见 `summary.json`，不将准备时的零调用或离线通过数当作新批次结果。批处理心跳改为无业务写锁的只读观察，另有 5 项专项通过，不据此倒推旧异常根因。见 [v17 记录](docs/GENERAL_REPAIRS_V17.md)。

真实 v5 于北京时间 18:10:54 收齐 70 项，49 项通过：简单 24/24、中等 17/23、复杂 8/23。相对 v4 新增 NotificationCard、AttendanceRoster、SupportTicketConsole，保持通过 46 项，MediaReviewStudio 与 SchemaMappingWorkbench 回退，净增 1 项，不算全面改善。20 项预算耗尽、1 项响应未知；未知请求未重发，用户授权保留第 48 项并继续其余 22 项。124 次调用有 123 份收据，已知 2,951,847 Token 为下界。配对汇总、21 项遗留和 3 个已执行 Python AST 单元的 Notebook 在 `experiment_runs/analysis_real_v5_vs_v4_20261128/`；分析工具相关 11 项保护测试单独计数。详见 [真实 v5 结果](docs/REAL_EXPERIMENT_V5_20261128.md)。本轮没有改写旧 v4 或离线结果，没有中途修改实现，也没有提交下一轮任务。

## 2026-11-27 后续 v16 事件校验与状态修复证据

修正原生事件前缀／源证明守卫的绑定误报，DOM修复补相关状态与启动方法；源归属明确的函数属性和纯重复组件注册在既有语法入口保守规范化。共享Prompt补存储／回退、watch和键盘守卫；不改候选门、阈值、预算或完整SSM＋模型生成路线。48模块313项同版回归及独立目录运行通过；70项旧产物重放46通过、23未通过、1旧未知，无参考通过项回退，新增HabitWeekTracker通过。离线报告和Notebook在 `experiment_runs/composed_v16_full_review_20261127/`。后续真实v4于北京时间13:13启动、18:46完成70项收集，48通过；简单23/24、中等16/23、复杂9/23。相对真实v3新增35、保持13、回退2、均未通过20。19项预算耗尽、2项运行异常、1项模型结果未知仍保留；用户授权不重发未知调用而继续剩余任务。冻结代码／预算／阈值未变，已知2,804,643 Token不是完整总消耗。真实配对报告和Notebook另存 `experiment_runs/analysis_real_v4_vs_v3_20261127/`，不与离线46项混算。详见 [真实实验结果](docs/REAL_EXPERIMENT_V4_20261127.md) 与 [v16记录](docs/GENERAL_REPAIRS_V16.md)。

## 2026-11-26 后续 v15：源码传输和事件方法归属

修正Windows临时源码CRLF二次扩展，恢复内联源码／SSM匹配；事件方法存在性复用父级AST所有权，不再依赖方法名文本。45模块298项同版回归及独立副本通过，旧版6方法有15个失败子场景、0异常。完整70项同版离线重放为45通过、24未通过、1旧模型结果未知；没有环境重放错误或参考通过项回退。该45项包含前期已修好的两项，不冒充本版新增2项或真实模型新生成通过率。941个重放载荷、305个验证载荷及8651个历史文件核验通过，报告和Notebook在 `experiment_runs/composed_v15_full_review_20261126/`。事件前缀／守卫校验与DOM修复上下文遗漏已补RED，下一版继续处理；付费70项尚未启动。详见 [v15记录](docs/GENERAL_REPAIRS_V15.md)。

## 2026-11-26 后续 v14：父组件初始化恢复闭环

原有纯初始化证明可识别源已声明prop的this.prop残留，并替换成源工厂对应的San初始化；未知状态与副作用不放行。当前21项、5模块专项及独立副本通过，旧版4项RED中3失败、0异常。三项生产重放中TopologyEditor运行恢复，候选通过原有源码初始化指纹证明与回退门，但生命周期、嵌套写回及结构仍失败；两个通过对照无回退。未改门禁／Prompt／预算／阈值，原型拒绝证据保留，历史测试分版记录，不将v13的288项与当前专项相加。报告和Notebook在 `experiment_runs/parent_initialization_v14_review_20261126/`，详见 [v14记录](docs/GENERAL_REPAIRS_V14.md)。整体通用修复及下一批70项尚未完成，没有真实模型／云库访问。

## 2026-11-26 后续 v13：子组件初始状态恢复

按源／目标注册图恢复缺失的纯常量状态与有限prop浅复制初始化，不覆盖复杂工厂和既有字段值；源码不变，原候选门不变。41模块288项同版回归、独立副本和六项真实浏览器重放完成。MonitoringDashboard的12条SVG警告消失，设置表单的初始化诊断消除，候选被接受，但整体仍失败；六项保持2/6。70项仅解析审计另存，69份完整代码无剩余语法失败，不是全量浏览器通过率。报告及Notebook已归档；真实模型／云库访问0。详见 [v13记录](docs/GENERAL_REPAIRS_V13.md)。之后父组件初始化按新版本记录，不合并不同版本测试总数。

## 2026-11-26 后续 v12：数组参数声明与冗余根条件

既有浏览器属性修复层支持源数组形式 props 的数字／布尔字面量证明，并在严格归属条件下真实删除源码没有的恒真原生根条件；不放松作用域比较。39 模块281项同版关联回归及独立副本验证通过，6项旧版RED中3失败、0异常。六项冻结重放仍2/6通过，无新增通过或已选通过项回退；MonitoringDashboard接受局部改进，高度类型错误消失，但12条SVG运行警告使编译／运行仍失败，不能记为整组件通过。报告和Notebook已归档，历史及拒绝候选保留。未调用真实模型、访问云库或重启服务；不外推新70项通过率。详见 [v12记录](docs/GENERAL_REPAIRS_V12.md)，证据在 `experiment_runs/composed_v12_followup_review_20261126/`。

## 2026-11-26 核验归档 v11 数组副本和子组件字面量

补齐中断时未完成的报告与Notebook：275项同版关联回归及独立副本验证通过，六项冻结重放中PlaybackQueue新增通过，PasswordStrengthMeter保持通过，另外四项仍失败。数组容器复制与共享记录写入分别判定；子组件字面量最小浏览器用例恢复，但实际MonitoringDashboard仍受数组形式props和额外根条件影响，不能宣称已修复。旧RED、预检中止、拒绝候选与历史结果保留；没有模型调用或云库写入，不推算新70项通过率。详见 [v11记录](docs/GENERAL_REPAIRS_V11.md)，报告及Notebook在 `experiment_runs/composed_v11_followup_review_20261126/`。

## 2026-11-20 后续：v10 三项语法阻断恢复与同版回归

仅修改现有浏览器语法层：源码注册组件图约束的多余选项闭合符、源码匹配的外置 trackby、有限标量／完整方法缺失闭合符。整份程序与导出归属检查、未遮蔽原生引用及普通回退门保留；不整体生成代码，不改变生成／修复 Prompt、预算或阈值。

保留13项旧版RED（6失败、0异常）；当前35模块264项关联回归同版全通过，独立目录 AST／LangGraph／API／前端／下载／浏览器也通过（记录响应模型替身，真实云调用0、原数据库未改）。三项冻结产物均恢复语法，真实新浏览器重放后仅PasswordStrengthMeter完整配置检查通过；MonitoringDashboard和TopologyEditor仍保留真实初始化／运行／语义／DOM失败，未放行。252个重放载荷、284个验证载荷及全部引用历史哈希核验通过。

未重测其余67项，不推算新70项通过率；v9完整离线43/70、真实v3模型15/70仍是原口径。报告和Notebook位于 `experiment_runs/composed_v10_syntax_review_20261120/`。未调用模型、写云库或重启用户服务，整体仍需继续修复。详见 [v10记录](docs/GENERAL_REPAIRS_V10.md)。

## 2026-11-20 后续：v9 父级钩子、最小初始化及真实模板恢复

生产代码新增明确导出父组件AST生命周期检查、精确源绑定的最小纯初始化恢复候选与窄诊断细化门、合法原生value绑定空白识别、源拥有的文本／属性修复及有限字符串class真实序列化恢复。生成与修复共享约束v6，保持完整SSM＋模型、预算、阈值及普通候选回退。不是整组件规则生成或组件特判。

首版247项验证后，18项实际回放暴露CommonJS源归属遗漏，已冻结STOPPED及原实现。补齐后249项同版回归通过、无模块超时；完整主版本回放42/70又定位一处局部module变量误报。最后仅元数据函数按词法绑定计数，并更新清单：保留2项RED，当前9项AST专项及独立运行通过，249与9分版，不合计为258项同版。

最终已有代码有效离线 **35→43/70**，新增8项、原通过无回退，仍27项。重新检查69份相同有效代码，无新代码提案；在源码／代码／输入／渲染实现相同且AST差异仅元数据的证明下，明确复用65份旧浏览器捕获，CourseModuleAccordion当前版本另确认1份；3份语法失败先停，未知TaskManager不重试。所有7166历史文件与955主回放文件哈希不变。真实v3模型仍15/70，不回写成43/70。最终报告和Notebook在 `experiment_runs/composed_v9_scope_review_20261120/`，原42/70与所有预检保留。未调用模型、重启用户服务或写云库；仍需继续watch／timer／写回／语法／DOM通用闭环，详见 [v9记录](docs/GENERAL_REPAIRS_V9.md)。

## 2026-11-20 后续：v8 初始化顺序、内部键流与 select

生产实际接入最小默认值恢复优先提案、完整纯源 prop/data 初始化顺序和克隆恢复、跨方法有限键参数流证明、源匹配 select 公共 ref／attached／updated 同步，以及语法／契约／评估共用的精确内部实现证明。分析器异常明确阻断。生成和修复共享 San 约束 v5，定向诊断与 SSM 选择同步；完整 SSM＋模型路线、预算、质量阈值不变。

70 项冻结产物重放完成：69 项有代码重新评估，其中66项保存真实基线浏览器捕获、3项语法失败按语法优先门停止；TaskManager 未知产物不重试。v8 检查基线 30/70，规则后 35/70；相对 v7 的有效 33/70 新增 2 项、原通过无回退，仍有 35 项。20 次候选严格改善接受但不等于20次完整迁移通过。真实 v3 模型批次仍为15/70，历史7166文件及v7引用411文件不变。报告追加 CAPTURE_SCOPE，Notebook 阅读使用 analysis_verified.ipynb，不覆盖原件。

225 项关联回归同版通过：首次并行216项完成、1模块超时保留，隔离复测其9项177.419秒通过，再核验同版合并；不是首次全绿。独立系统副本真实 AST／持久化图／API／浏览器通过，模型明确替身、云调用0、原数据库未改。引擎99项来源为89原件、2既有转换、7演进、1新共享证明，不伪装复用。

报告和Notebook在 `experiment_runs/composed_v8_review_20261120/`，实现／候选／门禁／原始截图在 `composed_v8_final_replay_20261120/`。还定位到纯初始化恢复与门禁组合冲突，以及生命周期正则对字符串键／函数属性和父子归属的误判，4项后续TDD复现失败；这些并未宣称已经修好。继续通用修复，不启动新模型批次、API／Worker或云库写入。详见 [v8记录](docs/GENERAL_REPAIRS_V8.md)。

## 2026-11-19 后续：v7 原生控件、computed 值消费与默认值恢复证明

通用修复已接入实际系统：源匹配的普通 input／textarea VALUE 反射（含空值和已有双向绑定）、readonly computed 集合消费，以及整份代码精确匹配现有 prop 默认值规则的 runtime 恢复诊断谱系。没有修改生成／修复 Prompt、引入整组件规则生成、提高预算或降低阈值。

205 项关联回归全部通过；仓库外独立运行验证通过（实际 AST／持久化图／API／浏览器，模型明确为记录响应替身，原数据库未更新）。70 项冻结产物的有效离线通过从 28 增至 33，原通过无回退，仍有 37 项；真实模型 v3 仍为 15/70，不回算历史通过率。40 项明确复用 v6 相同代码捕获，25 项保存新浏览器证据；历史 7,166 文件未变。

3 个真实失败产物通过隔离默认值规则恢复 runtime，结构失败继续保留；组合提案还有额外变更时仍可能被拒，不把隔离正例当成生产全路径完成。依赖 props 的 data 初始化时序、select 与其他遗留继续保留。未调用模型、未重启 API／Worker，不建议马上重跑 70 项。报告与 Notebook 在根目录 `experiment_runs/composed_v7_review_20261119/`，实现及完整证据见 [v7 记录](docs/GENERAL_REPAIRS_V7.md)。

## 2026-11-19 后续：真实 70 项复盘与 v6 通用闭环修复

真实 v3 新生成批次结束为 15/70。逐项对照首轮覆盖 70 项（v1 的 49 项＋v2 补充 21 项），新增通过 5 项、回退 2 项；候选门共记录 67 次新问题回退。复盘发现可解析模板提前返回、HTML 属性路径解析、computed 消费者与 getter 不同步、标准闭包误拒，以及模型修复后没有同轮规则复核等衔接问题，不再简单归结为模型随机。

上述机制已作源匹配的通用修改：保留完整 SSM＋模型生成、现有 Prompt、阈值与模型额度，不恢复整体源 AST 生成或组件名特判。新原始模型输出、规则中间哈希与最终候选分别记录，最终复测／回退照常运行。194 项关联回归及另 2 项持久化闭环测试通过；系统实际复制到仓库外验证真实 AST、LangGraph、API／前端／下载和浏览器，模型明确使用记录响应替身，云模型调用 0、原数据库未更新。

全部 70 项最新冻结父版本完成离线重放，42 个产生候选、26 个严格改善接受，原通过无回退，满足配置检查的已有代码由 15 项变为 28 项；仍有 42 项未解决／无产物。这不是新的真实模型通过率。7,166 个冻结文件前后 SHA 核验一致，TaskManager 未知调用不重试。结果、42 项遗留、两轮全部诊断覆盖矩阵和 Notebook 位于根目录 `experiment_runs/composed_v6_review_20261119/`；完整候选与浏览器证据位于 `experiment_runs/composed_v6_final_replay_20261119/`。详见 [v6 记录](docs/GENERAL_REPAIRS_V6.md)。

已进一步定位恢复运行后的控件诊断谱系问题，尚未更改门禁；原生 VALUE 属性后续校准虽然 DOM 一致，但 select 初始空值仍有 live selection 差异，未接入生产。上述未完成项明确保留，暂不启动下一次 70 项模型重跑。

## 2026-11-19：70 组件问题驱动的通用修复与全量冻结复核

覆盖 70 个不同组件、72 条跨版本任务的全部 49 类已观测诊断（其中最终父版本 38 类）。共享生成／修复 San 约束、属性级语法定位与源匹配修复、格式无关 methods 展开、内部动态赋值完整 caller 证明、工厂 AST 误报纠正、内联 props／纯字面工厂、computed 选项漏检与有界搬迁、条件分支投影、被动资源／样式证据容量和拒绝缓存保护均已落地。规则按源码结构和契约匹配，不按组件或方法名特判；生成仍用完整 SSM＋模型，不恢复整体确定性生成、不扩大预算、不降低阈值。

最新 **174 项关联回归通过**；系统目录外副本的真实 SSM AST、持久化 LangGraph、API／前端／下载、浏览器及候选门验证通过，模型明确为记录响应测试替身。70 个组件的 72 条冻结记录全部复核，新增源 computed 检查后静态通过记录 28→37、编译运行 54→56、结构 14→17、视觉 51→53；完整通过记录 12→17，原通过无退步。仍有 **55 条未通过／无完整产物**，不可宣称全部问题已修好，更不可当成同协议全新模型通过率。交互未配置仍 not_run，验证集／测试集未运行。

原冻结 3,816 文件完整性不变；本轮真实模型调用 0、云库写入 0，未重启用户 API／Worker。最新追加候选 7 条重新进行真实浏览器捕获，3 条被接受、4 条拒绝；未改变的代码明确复用已核验捕获并重做静态／解析。报告、49 类覆盖矩阵、逐条遗留、Notebook 及实现／回归源码副本位于根目录 `experiment_runs/general_repairs_v5_review_20261119/`，227 项文件 SHA 核验通过。说明见 [通用修复记录](docs/GENERAL_REPAIRS_V3.md)。v3／v4／v5 是本轮开发证据修订号，不是更换正式批次或支持范围。

内置引擎 98 项中 89 项保持原件、2 项既有转换、7 项显式演进，来源 SHA 保留。部署前须 API 与 Worker 一起重启，之后新建指纹一致的新批次；不恢复旧指纹检查点、不覆盖旧失败或费用，不重新初始化云库。

## 2026-11-18：最新五次任务的闭环 v2 通用修复

先只读冻结 5 次任务的 235 个登记文件、上传源码及修改前实现，共 479 项 payload；不改数据库或历史报告。对象键／简写等效表示、computed 命名空间漏检＋有界修复、候选诊断细化三项由通用 AST／证据规则处理，不依赖组件名。生成仍走完整 SSM＋模型，修复使用当前代码与投影差异；没有源 AST 确定性生成、公开实例代理、新增整份评估追加或扩大预算。

最终关联回归 165/165、零跳过（337.730 秒），含 13 项新增专项；独立副本的真实图／数据库／API／下载／浏览器检查通过，模型采用已记录响应测试替身，云调用 0。首轮旧 Prompt 字节等价断言失败摘要保留；最终用例仅允许新增一条 computed 读取禁用提示，其余内容仍与原实现逐字核对。

真实浏览器重放：Capacity 两次及 Dependency 的对象键／简写误报消除，Dependency 静态通过；Habit 规则候选静态／运行／视觉通过、22 个控件状态一致，但未获准归一化的 class 差异仍使结构失败；Poll 候选恢复到 5 个控件的进步可接受，但多余 span 继续失败。所有历史失败、not_run 与共 414835 Tokens 成本保留。新增云调用 0。详见 [说明与边界](docs/CLOSED_LOOP_V2.md)、[证据](docs/verification/2026-11-18_closed_loop_v2/README.md) 和 Notebook `2026-11-18_closed_loop_v2.ipynb`。工程测试不算迁移成功率。

## 2026-11-18：模板／DOM 通用比较与明确受限动态 setter 契约

用户明确同意仅按“源码内部可静态确认调用＋普通 data 状态键”验收动态 setter，不证明任意外部公开键等价。新请求登记 `san-supported-migration-v4`，旧请求、旧失败和原完整公开键口径不改判。详见 [实现边界](docs/SEMANTIC_COMPARISON_V1.md) 与新 Notebook `2026-11-18_semantic_comparison_v1.ipynb`。

三项通用修改：源／San 动态 class 固定 token 对称且保留拼接边界；DOM 原件不变，受控 class 表示归一化与控件路径／值差异分开诊断；setter 按 AST 行为、普通状态根、常量键、完整调用者体和保留／内联形式证明。不是按 setValue 或组件名特判，也没有恢复 AST 生成或代理。内置引擎 3 项显式增量已登记源／新指纹，其余复用清单继续验证；生成 Prompt、图、规则调度／模型账本和质量阈值不变。修复 Prompt 同步受限契约，新增 DOM 表示证据继续走紧凑修复上下文。

两次原失败共 90 个历史 payload 字节未变，另存与原请求匹配的两份源码并冻结。未改产物重评：HabitWeekTracker 模板 93.75% → 100%，受限 setter 通过、静态整体 pass，但 23 处 class 表示差异未获保守归一化批准，DOM 仍 fail；PollResults setter 通过，但真实多出 span、静态／结构仍 fail，控件路径变化不再误报成值变化。交互保持 not_run，不能把工程修复或离线重评计为新的模型成功实验。

最终合并回归 **152／152 通过，0 跳过，369.747 秒**：模块回归 102、新专项 16、修复上下文 10、模型路径准入 7、San 业务策略边界 7、范围记录 5、复用对照 5。前端 `npm run build`（含 vue-tsc）通过，系统 check 的 98 项引擎清单校验通过；系统目录外隔离副本验证图、SSM、修复候选、评估、API／下载通过，使用明确响应替身，实际云模型调用为 0。临时库不触及真实队列，没有改 configs/system.toml、提高预算或推送。已有 CRLF/LF 原件保留，按 `git -c core.whitespace=cr-at-eol diff --check` 核对新增行无额外空白。

本轮证据单独在 `docs/verification/2026-11-18_semantic_comparison_v1` 封存，旧 repair_context_v1 不覆盖。部署需重启 API／迁移 Worker、硬刷新并新建任务；不跨实现续跑旧检查点。新任务结果与人工检查仍需独立确认。

## 2026-11-18：删除完整评估追加，精简修复证据但不放宽校验

针对任务 ee5d500651ea484bafeac17873bd0e04 的真实修复输入 91,540 Tokens，先冻结 calls/2 请求／收据、SSM、evaluations/1 和接受的 revisions/1。修改前修复阶段及来源对照测试另存 before，不覆盖历史观察与费用。

按用户要求，删除模块化修复阶段追加 `json.dumps(evaluation)` 的逻辑。规则阶段仍接收原完整 SSM／诊断／视觉观察；仅在构造模型消息时折叠完全重复诊断（不同位置不合并）、把样式按属性／差异类型计数并保留路径和值示例、明确记录上游及摘要截断。DOM、属性存在性、控件状态及比较策略的独有信息进入紧凑诊断 details，不靠追加完整报告传递。

原 engine／旧修复 builder、生成消息及预期语义契约保留；只在完整通用 Prompt 的 SSM 序列化位置替换为按错误选择的分区，未知错误保守使用完整紧凑 SSM，已有聚焦分支不再重新添加全量内容。所选源码方法体、默认值和原契约不截断，不把缺少上下文解释为删功能许可。调用前保存 `repair-context.json` 证据哈希和选择范围，模型收据／候选复测／回退及额度不变，没有新增规则生成或实例 Proxy 路径。

离线重建真实失败请求：用户消息从 346,990 降至 107,019 字符，减少 69.16%；旧实际输入为 91,540 Tokens，修改后未调用模型，不给出伪造 Token／费用或迁移通过率。预期源契约比对相同，所有六类错误仍保留，完整原始证据不改。当前验证记录见 [repair_context_v1](docs/verification/2026-11-18_repair_context_v1/README.md)；未改用户配置、实际数据库／队列，不自动恢复或重跑旧任务。

验证完成：主链 102、输入整理 10、复用 5、动态 setter 模型准入 7、旧契约保护 7 项通过，共 131 项；仓库外独立副本主链通过。新建 `2026-11-18_repair_evidence_projection_v1.ipynb`，只读验证封存与离线报告，不覆盖旧 Notebook。真实模型质量和费用降幅尚未验证。

## 2026-11-17：纠正范围偏离，撤销规则生成，只放行动态 setter 预检查

用户明确指出：此前要求的是解除 `setValue` 中 `this[key] = value` 的模型前阻断，而非新增确定性源到 San 转换。此前 v2 接入偏离该要求，本次撤销，删除 `stages/business.py` 和主链内计划生成、专用静态绑定校验、`business_rule_checks_failed` 停止分支。现有生成 Prompt、原静态校验、浏览器评估、规则修复／模型修复、候选复测及回退均保留。

预检查只对 `source_dynamic_key_contract_unsupported` 放行，继续模型配置检查；其他源码语法、依赖及配置错误仍阻断。不改 Vue、不改键域、不保证任意公开键完全等价，不豁免生成结果质量。新任务范围 `san-supported-migration-v3`，初始来源 `generation` 且有模型收据；旧 v2 任务 dc9c942c547745ed989bc3db583af744 和封存证据不改写，也不算模型迁移效果。

`runtime/san_business_v1` 与 `research/` 仅离线保留，不在生产绑定或主链中使用。指南删除必填组件动作 JSON／零调用正常生成等当前操作说明；历史规则报告在前端明确标记已撤销来源。真实密钥、用户配置、任务库及队列均不修改，不自动产生付费调用。

本次检查：主链 102 项、动态 setter 模型准入 7 项、支持范围 5 项、原实验复用 5 项、研究契约保护 7 项通过；前端 22 项及正式构建通过。仓库外副本未复制业务实例运行时，仍完成原模型响应夹具链；原复杂源码在生成后主动暂停，只验证入模，不声称迁移质量通过。旧 79 个封存 payload 不变。结果及口径见 [撤销记录](docs/verification/2026-11-17_dynamic_setter_model_admission_v1/README.md)。

## 2026-11-17：现有复杂组件动态 setter 的有限生产接入

用户在 CapacityPlanningBoard 仍被阻断后明确要求补齐现有复杂组件。旧任务 b05e37a0254b4f5583d9c30c0f1bd3bb 及原源码 f84efcfbc0b57731e358ff24264f6600a3a64fa58e725290f77799f4e7ac1d02 保留；未修改 Vue、用户 TOML、实际库／队列或模型密钥。

新增 `stages/business.py`，将此前业务实例运行时限定为可规范化验证的单组件规则路径接入原 LangGraph。源码 Options／方法体自动保留、模板转成 San、源／SSM／运行时指纹绑定，实际目标仍由 San 渲染，不按组件名或固定键放行。普通生成 Prompt、修复 Prompt、规则调度及 engine 原件不变。新范围 `san-supported-migration-v2`，产物来源 `source_ast_rule_generation`，0 模型调用正常；规则路径检查失败以 business_rule_checks_failed 停止，不反复交给模型重写内联运行时。

真实反例与修正：方法体中的响应式依赖未进入循环热区，导致选中颜色滞后；San 的旧 option.value 兼容行为增加源端没有的属性。已修正私有表达式依赖传播及实际 option 属性，未给评估器添加忽略差异。完整任意公开键／所有公共 API 仍不宣称完成。

CapacityPlanningBoard 在真实整图和仓库外独立副本中六维通过，9 步交互通过，源文件哈希保持；离线重放结构／DOM 相似度 1、UI 100%、最终截图 SSIM 1／差异像素 0。外部调用 Symbol、字面点号键、data／watch／dispose／attach、一次键转换及异常身份均在生产导出与 Vue 对照。其他 22 个动态 setter complex 只做了编译盘点：总计 17 可编译、6 阻断，不能当成迁移通过。

本轮相关测试：主链 102、旧代理 41、业务运行时 13、契约保护 7、新范围 5、生产专项 5、原实现复用 5 均通过，前端 22 项和构建通过；末次诊断提示修改后再次跑生产专项及公开键 11 项。原生产“永不变化”测试的原件封存后，改为核验旧 payload／研究实现和显式版本变化，不跳过行为断言。真实云模型／上传／训练调用均 0；普通模型链的两次 exchange 是独立验证中的明确夹具，不混作复杂组件规则生成。

说明见 [DYNAMIC_SETTER_PRODUCTION_V1](docs/DYNAMIC_SETTER_PRODUCTION_V1.md)，证据位于 docs/verification/2026-11-17_dynamic_setter_production_v1，另建 2026-11-17_dynamic_setter_production_v1.ipynb。用户应重启 API／Worker、新建原 CapacityPlanningBoard 任务并独立人工确认，不恢复旧任务，不据本例宣称全批或独立测试通过。

## 2026-11-17：收敛到明确支持范围的生产迁移闭环

用户确认优先生产闭环，不再以完整任意公开实例兼容为本轮前提。保留唯一 LangGraph 主链及内置实验算法，不接入或删除代理研究，不放行仍不支持的动态键源码。新增服务端 `san-supported-migration-v1` 范围快照，随新任务参与请求哈希并进入报告；readiness／前端展示范围，旧任务不追溯改判。详见 [交付范围](docs/PRODUCTION_CLOSURE_V1.md)。本轮不修改用户 TOML、密钥、实际数据库／队列，也不启动付费模型、LangSmith 上传或训练。

验证完成：主链 102 项，新范围 5 项，原实现复用对照 5 项，旧契约保护 7 项，前端 22 项及构建均通过；仓库外独立副本以真实 AST／SSM／LangGraph／Puppeteer 完成修复候选、六维评估、下载和零调用阻断验证。模型为明确的响应夹具（两次 exchange），真实云模型调用 0。保存 [结果与指纹](docs/verification/2026-11-17_supported_production_closure_v1/README.md)，另建 2026-11-17_supported_production_closure_v1.ipynb，不覆盖已打开的旧 Notebook。尚待用户新建一条真实模型任务和独立人工验收，不能据工程检查声称论文通过率或完整兼容已达成。

## 2026-11-17：继续补自动内联树／父事件／错误路由及读取时序（仍未完整发布）

新增 runtime/san_business_v1/template.cjs、tree.cjs、events.cjs。静态 const 内联 Options／模板／注册从源 AST 直接编译为 San 树，拒绝无法解析的组件及私有子依赖；不是手工可信父子 metadata。支持已测的多参数／数组／once 事件、渲染时成员引用快照、严格函数接收者、动态替换回调数组、父 props／inheritAttrs=false 动态 attrs、连字符 attrs 原名、ref／parent／root／options 身份及祖先捕获。无 Vue 组件／渲染器；Node 只解析。

实际中间反例包括 this 严格身份比较被误报逃逸、data-note 变成 dataNote、原生局部更新漏读 getter、未用字段误触发整组件更新、隐藏分支旧读取、方法覆盖立即替换已安装事件、可选成员调用导致严格函数 this 指向桥接对象。分别修 AST 检查、源属性名映射、惰性通知／实际渲染读依赖、事件渲染快照与统一错误分派。source 自动编译探针新增 getter／隐藏分支／未用字段，值探针 12 类值＋带副作用 toString；单根 pre watcher 递归按原版本 101 次回调、count 102、nextTick 拒绝且不提交待渲染 DOM。有限证明不推广为任意全局时序等价。

本轮最终新专项 **20 项通过（32.673 秒）**，旧 v1–v7 **41 项通过（63.472 秒）**，默认生产边界 **11 项通过（15.044 秒）**；同一实现指纹下六份探针及冻结 ProductFilterPanel **11 步交互通过**，UI 100%、SSIM 1、不同像素 0。结果封存到 docs/verification/2026-11-17_san_business_instance_v1_tree_partial；首轮 47 payload、旧 v1–v7、原185文件生产基线不变，Notebook 只追加新记录。

完整契约仍未完成：slots、动态／函数／循环 ref、自动 attrs 透传、跨 root／复杂异步递归、广义模板及副作用顺序、生成／校验／修复／候选门集成未闭合；research v7 的 keyed 内存候选也尚未进入新导出，不能把其4/4套用给新组件树。保持 full_contract_complete=false、production_admission_eligible=false 和默认源阻断。无模型、LangSmith、训练、实际库／队列写入、commit/push；目前不要求用户重启或付费复跑。

## 2026-11-17：San 业务契约、可执行源编译与冻结样本交互重放（部分实现）

用户确认保持 San 迁移目标，不再复刻 Vue 私有实例／vnode 图；另立 san-business-instance-v1，不回写 v1–v7 失败、分母或费用。任意字符串／Symbol 业务键、ToPropertyKey、对象／ref／别名和公开功能仍需实现或明确阻断，不能缩成固定六键或简单值。契约与实际进度分别见 docs/SAN_BUSINESS_INSTANCE_CONTRACT_V1.md、docs/SAN_BUSINESS_RUNTIME_V1.md。

新增 runtime/san_business_v1：源 Options／AST 自动编译脚本、refs 和 DOM 策略，真正 San constructor 中隔离业务与原生 receiver；data() 原对象、简单父 props／watch／hook DOM 顺序、事件配置回调／once／model、forceUpdate、卸载后 watcher、跨导出共享内核均有实际对照。内嵌独立 @vue/reactivity／@vue/shared 3.5.45，不加载 Vue 组件／渲染器；不是零 Vue 依赖。修正默认工厂输入、冻结空 data、显示与 Symbol input、连字符 props／声明 emits 与 attrs 分类及 Windows 导出字节指纹；未实现根 ref／vnode 回调和原生父事件路由明确拒绝。

保留实际中间失败：初始 DOM 属性／key 表达不同，早期 Windows 换行导致 manifest 与导出字节不一致，卸载 watcher 错误地继续回调，新增 attrs 对照未归一化 display-name／误删 onClick／错误保留 key。现分别修实际 DOM、经独立核实后的模板身份映射、字节写入、inactive scope 和输入分类。不降低旧阈值或修改原始浏览器证据，早期观察不冒充最终源码绑定。

最终本轮新专项 **18 项通过（37.111 秒）**，旧代理 v1–v7 **41 项通过（76.907 秒）**，默认生产公开键专项 **11 项通过（19.396 秒）**；以封存 unittest 日志时间为准，summary 中 subprocess wall time 包含启动开销，不混为同一计时。新报告分别包含 92 个有限业务案例、自动源编译浏览器对照、5 个公共 API／父子夹具、12 类值和 4 项共享／拒绝控制，不累加为迁移成功样本。

冻结 ProductFilterPanel 的原 source／第 3 版 San 模板离线派生新产物，实际执行 11 步搜索／分类／库存／排序／价格／选中／清空／空结果；初始及每步 DOM／样式／控件状态一致，初始结构及原始 DOM 相似度 1、UI 100%、SSIM 1、不同像素 0。静态范围仅为 canonical source Options／receiver 绑定，不冒称旧完整语义分析器已适配。scripts/verify_san_business.py 可重现本轮；最终源码／输入／测试／浏览器／截图／SHA256SUMS 封存至 docs/verification/2026-11-17_san_business_instance_v1_partial，旧封存及 185 文件生产基线保持。

**完整修复及生产接入尚未完成**：默认生成／验证／修复／候选门／API／前端未导入新模块，自动组件树、祖先错误捕获、slots／动态 attrs／refs、复杂父事件和递归／副作用顺序仍需闭合。full_contract_complete=false、production_admission_eligible=false，旧 source_dynamic_key_contract_unsupported 保持。无模型／LangSmith／训练／实际业务库或队列写入、commit/push；无需重启或付费复跑。Notebook 仅追加两格，原 21 格内容不变。

## 2026-11-17：代理研究 v7 修复单元素根 keyed 组件重建（未接入生产）

继续用户授权，定位固定 San 3.15.6 的 ForNode._updateArray：仅 nodeType=ELEM 允许移动，组件不在 LIS 静止项时进入销毁／重建。新增独立 research/public_instance_v7，按精确上游版本及源码 SHA-256 生成内存候选，只对已检查的同步、单元素根组件启用原移动路径。不改固定 engine、v1 至 v6、封存、生产 Prompt／规则／配置或源 Vue，不按组件名特判。

相同有限树场景旧 v6 3/4、候选 v7 **4/4**；无代理原生对照也由 bSame=false、count 丢失变为保留实例／count。另有原 Vue／原 San／候选 San 三页对照，13 次连续更新验证实例、状态、原生 props／index／事件和普通元素路径，2 项限定案例一致。9 项实际拒绝边界覆盖多根／条件根／组件根／过渡及不支持 key；拒绝时未移动／销毁旧实例，但不承诺回滚已经设置的源 Data。

首轮扩展原生探针整体失败，逐步字段均一致，差异仅最后 raw San 整树 dispose 顺序；最终分开列表更新案例与最终销毁观察并保留 native_disposal_order.equal=false。该 native 差异不由 keyed 补丁修复，owner 桥接后的实际卸载顺序继续由树探针验证。不将修改探针记录等同为修复了原生销毁。

候选下既有 root 6 项、调度 8 项、控件及每页 7 条 watcher 保持；非 DOM 94 项／写入 5 项和 8 控制／owner 10 控制保持，非 DOM 仍使用原 San 及明确屏障测试替代。最终合并 **41 项通过，110.122 秒**；生产专项 **11 项通过，27.472 秒**。首轮专项 7 项中 1 项失败、43.116 秒为中间结果不累计。九报告＋十一 cjs＋一测试共 **21 payload** 封存至 docs/verification/2026-11-17_public_instance_proxy_v7。详见 docs/PUBLIC_INSTANCE_PROXY_V7.md。

代理动态 child props、完整私有图／初始化／异常／过渡及真实 SSM 编译／导出／加载仍未闭合；下一步先补动态 child props 的真实父子同步反例。arbitrary_public_key_contract_complete=false、production_admission_eligible=false 和生产契约阻断不变。不把研究循环 key 边界当成缩减 setValue 任意公开键的授权。无模型／LangSmith／训练／实际库或队列写入／commit/push，无需重启或付费复跑。

## 2026-11-17：代理原型 v6 父子 owner／循环作用域（3/4，keyed 未解决）

新增 research/public_instance_v6，沿授权先验证，不改旧版本／封存和生产。实际 San runtime.owner 对应已登记父 owner，逻辑 parent/root 指向真实记录，子 scope 独立；family nextTick 等待成员队列。真实 DocumentFragment 初始构建与顺序批量清理使挂载／卸载 DOM 可见性、顺序一致。条件移除后的 unmounted 排到父 post 队列，不同根互不清理。

四个有限树场景旧 v5 0/4、新 v6 **3/4**，**keyed 重排仍失败**：a/b/c 的 count 均为 1，改为 c/b 时 San 把本应保留的 b 销毁并重建为 count=0。新增不含 Proxy／响应式内核／owner 的原生 San 3.15.6 对照也重现 bSame=false、bDisposed=true、c:1/b:0；当前定位到原生更新路径，尚未定位具体算法行。不靠改 Prompt、忽略 key、仅比 DOM 或回填状态判通过，也未改固定引擎。旧 0/4 是新增树证据，不是旧迁移率被改为 0%。

首轮树对照 2/4，修正真实挂载可见性和兄弟卸载顺序后 3/4；keyed 失败保留。已有 root 6 项、调度 8 项、控件每页 7 条 watcher 回归保持，非 DOM 94 项、写入 5 项／8 控制及 root 10 控制保持，屏障替代继续明确声明。目标仍有 VueReactivity 依赖但无 Vue 组件运行时。

最终合并工程检查 **34 项通过（93.577 秒，旧 28 项＋新增 6 项）**，其中包含确认 keyed 失败仍被识别的反例，**不等于树行为全部通过**；生产专项 **11 项通过（30.039 秒）**。专项 6 项 20.819 秒为中间验证不累计。八份报告与十份源码／测试共 **18 payload** 封存至 docs/verification/2026-11-17_public_instance_proxy_v6。没有全系统／30 组件／模型重跑或论文新增样本。

优先下一步定位修复已冻结的原生 keyed 差异；动态子 props、任意深度／循环／key、跨 root 调度、私有实例图和真实编译／加载仍未完成。arbitrary_public_key_contract_complete=false、production_admission_eligible=false，生产阻断不变。详见 docs/PUBLIC_INSTANCE_PROXY_V6.md。无模型、LangSmith、训练、实际库／队列写入、commit/push，无需重启或付费复跑。

## 2026-11-17：公开实例代理 v5 root owner 生命周期与清理（未接入）

继续先兼容验证再接入的授权。v4 没有 owner hooks，直接原生 dispose 会绕过代理句柄清理；新增 research/public_instance_v5，以每实例 owner helper 连接 beforeMount/mounted、beforeUpdate/updated、beforeUnmount/unmounted。hook 的业务 this 与原生 receiver 分开，hook 内 $watch 归属 owner，直接原生销毁、句柄销毁都停止 scope 并 cleanup；beforeUnmount 在旧 DOM／活 scope，unmounted 在 DOM 已移除／scope 已停时执行，之后才标 isUnmounted。保留卸载后的 $el 引用，不伪造 vnode。旧代码／封存、生产链、Prompt、阈值、配置和源组件不改。

新增有限浏览器场景旧 v4 **0/6**、v5 **6/6** 一致；0/6 只是新增 owner 场景此前未连接，不改写旧 v4 测试或论文迁移率。另有 owner 已连接的 **8 项** 实际调度、控件及每页 **7 条** watcher 回调回归，**10 项** owner 边界控制通过。非 DOM 原生 94 项、写入 5 项及 8 项控制保持，屏障测试替代继续明确声明，实际 DOM 证据来自隔离 Edge；目标仍有独立 VueReactivity 依赖但没有 Vue 组件运行时。

最终 v1 至 v5 合并 **28 项通过（70.162 秒，含旧 22 项及新增 6 项）**；生产公开键／控件专项 **11 项通过（25.828 秒）**。专项 6 项 19.309 秒、补指令防护前合并 28 项 65.115 秒为中间结果不累计。七份报告及九份源码／测试共 **16 payload** 封存至 docs/verification/2026-11-17_public_instance_proxy_v5，绑定最终代码，不作为论文新增迁移样本或全系统重跑。

实际修正：San dispose 内部调用 detach 被外部 detach 防护误挡，仅允许 unmounting 内部路径，外部 detach 仍拒绝；封存前补查真实 s-transition 指令防护并重跑。详见 docs/PUBLIC_INSTANCE_PROXY_V5.md。每实例保留 dispose／attach 幂等防护，不声称卸载后所有 wrapper 均恢复。

完整父子／循环作用域、初始化 hooks／组合式注入、过渡／异步卸载／祖先异常、私有实例图、所有调度交错／递归保护和真实 SSM 编译／加载仍未闭合。arbitrary_public_key_contract_complete=false、production_admission_eligible=false，生产阻断保持，不以 root 夹具范围缩小用户契约。无模型、LangSmith、训练、实际库／队列写入、commit 或 push，无需重启或付费复跑。

## 2026-11-17：公开实例代理 v4 渲染／nextTick 调度（未接入）

先以同一实际浏览器探针对旧 v3 复现：8 个有限场景只有 3 项一致，5 项不同，包括无 watcher／只有 pre watcher 时 tick 早于 DOM、回调读旧 DOM、post 侧写顺序及 Promise 身份。新增 research/public_instance_v4，以原生通知后的真实渲染完成标记、共享完成 Promise 及 post 分批处理修正；不改 v1/v2/v3 源码或封存，不改生产 Prompt、引擎、配置、源 Vue 和历史产物。

最终浏览器前后对照 **v3 3/8 一致、v4 8/8 一致**，无 warning/error；v4 实际控件两页也通过，仍各有 7 条实际 watcher 回调。非 DOM 原生 94 项、写入 5 项及 8 项控制保持。目标无 Vue 组件运行时但仍有显式 VueReactivity 依赖。卸载只验证取消 owner watch 及保留既有 tick 回调，不声称完整生命周期闭合。

Node 非 DOM 夹具新增调用原生 San 调度后打印结果不退出，本机源码选择未关闭的 MessageChannel；两次运行被中断，不算完成通过。v4 非 DOM 夹具显式改注入微任务屏障替代，报告记录 node_render_barrier_is_test_double=true；实际 DOM／San 调度结论全部由独立浏览器取得，生产与 engine 不改，也没有修改全局 MessageChannel。详见 docs/PUBLIC_INSTANCE_PROXY_V4.md。

最终 v1 至 v4 合并 **22 项通过（50.132 秒，含旧 17 项及新增 5 项）**；既有生产专项 **11 项通过（28.071 秒）**。中间 5 项 16.708／27.132 秒不累计。最终前后浏览器、控件和非 DOM 5 份报告及源码／测试 6 份共 **11 payload** 封存至 docs/verification/2026-11-17_public_instance_proxy_v4。没有全系统、30 样本或模型重跑，不计论文新增迁移样本。

完整私有图、父子／循环作用域、生命周期 hooks／异常／递归保护和真实编译／加载仍未闭合；v3 原生重入及事件口径差异保留。arbitrary_public_key_contract_complete=false、production_admission_eligible=false，生产阻断保持。无模型、LangSmith、训练、实际库／队列写入、commit 或 push，无需重启或付费复跑。

## 2026-11-17：公开实例代理 v3 嵌套控件写入（未接入）

继续用户授权的先兼容验证路径。本轮针对 v2 明确拒绝的原生 Data.set 嵌套写入，新增 research/public_instance_v3，不改 v1/v2 文件／封存，不改生产引擎、Prompt、配置、旧源码或费用。控件经同一源响应式状态写入，保留别名、数组项、ref 身份；按根合并镜像通知，支持已测 silent／silence／quiet／force 语义及调用方 option 身份。监听器回写不再在内部保护期间绕过源状态；缺失父对象和同步 watcher 内原生重入仍拒绝。

v3 重放原有 **94 个有限对照一致**，新增 **5 项** 嵌套写入对照和 **8 项** 控制成立。实际隔离 Edge 两页经输入、复选框开关、下拉选择和字面点号键输入后状态／DOM 一致，每页 **7 条** 实际同步 watcher 回调逐条一致；公开 data/watch/dispose 同名赋值不破坏内部句柄。目标无 Vue 组件运行时但仍显式使用独立 VueReactivity 内核。

最终 v1/v2/v3 合并 **17 项通过（21.334 秒，包含旧 13 项与本轮 4 项）**；既有生产公开键／控件 **11 项通过（24.760 秒）**。修正后专项 4 项 5.604 秒是中间结果，不累计。未全量重跑系统／30 组件或模型，不作为论文新增迁移样本。最终三份结果及五份源码／测试共 **8 payload** 封存至 docs/verification/2026-11-17_public_instance_proxy_v3，SHA-256 核验。

真实失败：初次普通权限启动浏览器等待超时；许可隔离浏览器中又发现源页三击未全选导致 staredited，补充实际状态诊断，明确 Ctrl+A 后重测通过。没有靠改源组件掩盖错误。详见 docs/PUBLIC_INSTANCE_PROXY_V3.md。

仍不承诺原生 San 嵌套 change 事件逐字节等价，使用根级失效通知；不是原子回滚事务。完整私有 vnode 图、生命周期／异常／作用域、development 内核限制、真实 SSM 编译／加载均未闭合。arbitrary_public_key_contract_complete=false、production_admission_eligible=false，生产阻断保持。没有模型、LangSmith、训练、实际库／队列写入、commit 或 push，无需重启或付费复跑。

## 2026-11-17：公开实例代理 v2 响应式与读取修复（未接入）

沿用户授权继续修复，不改 v1 原型／封存或生产链。新增 research/public_instance_v2，采用本目录已安装的独立 @vue/reactivity 3.5.45 内核，不含 Vue 组件／渲染器，但属于新增运行时依赖，不能称为完全无 Vue 依赖；无新下载安装或锁升级。修复对象／循环与共享引用／ref 身份、computed 缓存、实际 $watch 与根级显式记录错误策略，并建立真实逻辑 proxy/data/ctx 关系，不用 typeof 或伪造 vnode 宣称完整等价。

另修复“公开值已变、San DOM 未变”：分开 San 保留的 initData 镜像，实际 Data.get 单次读取订阅依赖，订阅嵌套别名及逃逸 ref；根变更不重复发通知，不改全局原型，借用接收者保持、结束恢复自有描述符。内核缺少所需触发钩子会在修改前拒绝，不能直接换 production 构建；原生嵌套不可变写与 silent/force／子树策略仍未闭合。

最终 **94 个有限原生场景一致**；四张隔离 Edge 页（source/target × 普通/ref）实际计数 0→1→11、逃逸 ref 21、嵌套别名 DOM 9 一致。普通各 6、ref 各 8 条真实 pre/post 回调值和 DOM 文本一致，明确拒绝空日志比较。目标加载独立响应式内核但无 Vue 组件运行时，双方无 warning/error。8 项边界控制通过，包含单次通知、原生根写、描述符恢复及不支持路径拒绝。

最终 v1/v2 合并 **13 项通过（32.993 秒，包含 v1 原 5 项及新增 8 项）**；同组 19.760 秒为中间测试。旧公开键／控件 **11 项通过（28.267 秒）**。测试及研究结果不叠加为迁移样本，也未全量重跑系统／30 样本。native/browser/controls 及 5 个代码副本共 8 payload 封存至 docs/verification/2026-11-17_public_instance_proxy_v2；原生产运行时与 v1 封存指纹保持不变。

中间真实失败保留说明：cleanup 数组无接收者分派错误；记录错误函数返回值被误当 getter 结果；代理嵌套／ref 已变化而原生镜像／DOM 未刷新；过早取得 watcher 空日志。修正后增强反例再测。中间 JSON 不绑定最终源码，也未逐轮备份源码，不冒充最终证明。详细记录见 docs/PUBLIC_INSTANCE_PROXY_V2.md。

完整 Vue 私有 vnode／渲染图仍明确未实现，完整生命周期／调度交错、部分原生写策略及自动 SSM 编译真实 SFC／加载／候选门均未闭合。arbitrary_public_key_contract_complete=false、production_admission_eligible=false；source_dynamic_key_contract_unsupported 保持，Prompt／SSM／原引擎／阈值／配置／旧产物和费用不动。没有云模型、LangSmith、训练、实际库写入或 commit/push；目前无需重启或付费复跑。

## 2026-11-17：获授权的公开实例代理原型（未接入）

用户在确认原生 Vue／San 的 `data` 命名空间冲突后明确授权“允许内部公开实例代理，先验证兼容性再接入”。新增 research/public_instance_v1 独立原型和专项测试，不导入默认系统、不改变组件导出／加载、不修改 engine／SSM／生成或修复 Prompt／规则／阈值／配置。业务 receiver 与原生 San receiver 分开，内部 Data 由闭包／加载方句柄保存；源风格方法绑定业务 Proxy，键转换仍由原生 JS 赋值执行，任意额外字符串／Symbol 不被固定键白名单拒绝。

当前 Vue 3.5.45／San 3.15.6 的 **73 个有限原生场景一致**；覆盖字面点号键、转换顺序／异常、Symbol、业务 data/watch 等与 San 字段同名属性、绑定方法覆盖及基本只读行为。两张隔离 Edge 页在公开 data=null、watch=42 后继续实际点击与赋值，双方按钮文本 0→1→11、内部指针保持、dispose 成功，San 页无 Vue 运行时、无 warning/error；不是完整像素评估或实际组件 SFC 验收。

原型明确保留 **4 个实际差异**：声明状态对象的响应式身份、Vue 内部记录读取、`$` 任意键赋值后的公开读取、公开 `$watch` API。另有深层别名／ref、完整 computed 缓存／反射／调度、父子树与自动 SSM 编译等未验证。`arbitrary_public_key_contract_complete=false`、`production_admission_eligible=false`，不新增白名单或值域限制来改判通过；当前生产仍返回 source_dynamic_key_contract_unsupported。

最终专项 **5 项通过（14.445 秒）**，既有公开键／控件专项 **11 项通过（24.430 秒）**；首轮 5 项 12.163 秒及扩展阶段 5 项 10.224 秒保留为中间验证，不叠加计数。首次原生实验暴露 warn 前缀比较问题；随后实际发现 __proto__ 的 Vue 默认 globalProperties 继承键 defineProperty 分支差异，修复原型并增加重复赋值／描述符反例后重测。源码、双端版本／实现指纹与观察封存到 docs/verification/2026-11-17_public_instance_proxy_v1，6 payload 以 SHA256SUMS.json 核验；原独立重构验证的生产实现指纹全部保持不变。

本轮无真实模型／LangSmith／训练／实际库写入、无 commit／push，不回填历史样本结果。尚不能让用户付费复跑验证完整契约；后续先关闭这些反例并验证实例生命周期连接，再做可审计生成、校验和修复接入。详见 docs/PUBLIC_INSTANCE_PROXY_V1.md。

## 2026-11-17：r5 独立目录重构与实验实现内聚

用户要求按开题和既有实验复用完整模块化重构，不再引入不必要的新迁移模块，也不继续依赖“毕业设计”根目录。先核对选题报告中四维 SSM、few-shot／LoRA、LangGraph／LangSmith、TED、Puppeteer／SSIM／像素／计算样式和有限修复路线。本轮调整依赖及职责，不改变 Prompt 正文、规则顺序、预算或质量阈值；已有任意公开键与严格 DOM 未证明问题不趁重构豁免，也不把旧高通过率当作任意行为等价证明。

新增内部 `engine/MANIFEST.json` 登记 98 项来源（source commit `2b57afbc7d21f35cd7072f4f3d11e8cb43f6bf13` 及实际工作区文件指纹）：96 项逐字节保留，另两项是无副作用 package facade 及纯生成函数／类名规则常量提取。未复制旧完整 orchestrator 或 Flask 服务；静态、规则与修复 Prompt 仍来自原实现，主编排只有新系统的真实 LangGraph。独立 Node 依赖在 engine 内按原 package-lock 离线安装 30 包，未升级前端／浏览器锁或模型配置。`.gitattributes` 保留内置源码／证据字节，不让 checkout 改写清单指纹。

生成／修复从任务账本服务拆到 `stages/generate.py`、`stages/repair.py`，修复 body 的 AST 与拆分前相同，依赖显式传入以保留原测试边界。默认前端只加载真实迁移页，旧夹具页延迟加载；`worker` 为真实迁移别名，旧夹具显式叫 `development-worker`。历史 README／指南归档到 docs/history，六个依赖原数据的重放／冻结脚本移到 `tools/migration_system_history`，原冻结文件不变。当前架构、部署和保留决定分别见新 README、SYSTEM_GUIDE、docs/ARCHITECTURE、docs/REUSE_MATRIX；不是再追加一套并行的运行系统。

`Settings.repository_root` 保留兼容字段名，但值固定为本目录 engine，无父目录代码兜底。新默认库／检查点是 `var/runtime`，产物是 `var/artifacts`；旧 var 业务库和父目录实验产物未移动／删除／导入，本轮没有初始化或升级实际数据库，没有启动用户真实队列。SsmPanel.vue、ssm-model.ts、用户 system.toml 未改；原 Vue／San、失败／通过和费用不重写。

独立性验证在仓库外临时目录中实际复制源、配置、已安装依赖和前端构建；Python 读取审计拒绝原 checkout 的源码／数据（正常使用已有 Python 第三方运行环境），不设置父级 NODE_PATH、不用链接共享源文件。临时 API／SQLite、实际 AST 提取／LangGraph、规则／校验、Puppeteer、候选接受及下载全部通过，所有载入的系统模块来自副本；额外确认合法空元素、真正语法错误和已知未支持契约在模型前阻断。模型为明确响应测试替代，2 次 fixture exchange、实际云调用 0，不冒充真实模型成功样本。结果存于 docs/verification/2026-11-17_standalone_refactor，两个 payload 已用 SHA256SUMS 封存，并核对当前实现指纹。

复用对照专项 **5 项通过（96.340 秒）**：SSM 完全相同、生成 messages 完全相同、静态诊断／规则／修复 Prompt 相同、修复函数 AST body 一致和源码归属不变。配置／契约专项 **28 项通过（18.915 秒）**；生成边界 **18 项通过（17.972 秒）**；前端 TypeScript／Vite 构建及 Node **22 项通过**。

完整系统回归执行了 **408 项（2107.899 秒）**：406 项通过，2 项失败来自旧开发夹具的 subprocess 仍调用 `worker`，而该名称已明确切换到真实迁移 Worker；并非模型或评估分数回归。将两处夹具命令修正为 `development-worker` 后，受影响任务链路完整 **22 项通过（67.098 秒）**，配置／入口 **29 项通过（15.749 秒）**，并新增真实 Worker 别名路由断言。没有把第一次失败隐去，也没有声称以同一命令一次跑过新增后的全部 409 项。

收尾将普通测试中的提取／浏览器／契约路径也改成内部 engine；来源对照和冻结样本用例在缺少旧语料时明确跳过，不把它们伪装为新部署的运行依赖。受影响的 SSM、登记图和配置合计 **76 项通过（247.747 秒）**；最终完整模块化专项 **102 项通过（524.307 秒，无跳过）**，覆盖真实浏览器、冻结语法／规则闭环、原多维评估及工作台。当前原实验语料存在，历史用例没有因独立化而被跳过。运行时实现仍与仓库外独立副本验证指纹完全一致；只读 check 验证 98 项内部引擎，未初始化实际库。以上各组与完整回归有重叠，不相加为迁移样本数。

前端 README 中历次互相覆盖的“当前入口”和旧命令也已归档到 docs/history，现行前端文档只保留本目录构建、真实主入口及历史页边界，避免继续误用旧 `worker` 夹具说明。

中间验证不计成功：纯 builder 指纹最初误用 Windows 原始 CRLF 哈希，修正为原约定 LF 归一化；初次完整测试因此失败并中止后重跑。独立探针的两个夹具假设也修正：原规则可能无需第二次模型边界调用即可修好；小文字色差可能在既有阈值内，不应强求修复。最终用显著布局／背景缺陷覆盖真实模型修复候选路径，未降低阈值或伪造评分。新建证据清单中的手抄哈希也在校验发现后更正，payload 本身未改。未执行真实模型、LangSmith 上传、LoRA 训练、commit 或 push；整个历史 30 样本的模型通过率未重新测量，不宣称重构提高了该统计。

## 2026-11-17：ProductFilterPanel 公开键能力提前阻断与控件状态检查

原任务 `ea3808cfe9ff4ae7b301e5c8d593e3aa`、3 次模型调用、87999 Tokens 和 repair_budget_exhausted 失败保留。先冻结 45 个历史任务文件、源输入和 freeze.json，共 47 payload。源 SHA-256 `aed0d49a2bab60b3103e50beb0236320d35f7fb9d8bd2341db36a65be65e817a`；原接受 revision 2 不修改，最后一次同代码响应的拒绝记录不改写。

本轮没有实现任意公开键的完整迁移：用户此前保留该契约，不能把 `this[key]=value` 简化为几个固定状态键。原生 San 测试证明点号键会被 data.set 当作路径；Symbol、实例运行时命名空间等仍未证明。新增精确能力预检查复用原共享方法识别器，源合法但不支持时，在 SSM／模型 preflight／生成之前返回 `source_dynamic_key_contract_unsupported`，保存具体位置和源码绑定诊断；真实临时数据库图验证模型调用／Tokens 均为 0。这是已知不支持能力的提前识别及避免无效调用，不是 ProductFilterPanel 语义已修好或迁移已通过。其他未知方法形状仍受原静态检查和门控约束。

补齐初始态控件 live value／checked 比较，多选 select 采集选中值列表。即使 HTML 或截图相同，实际值不同也产生明确错误并使结构失败；相同值只作为独立证据，绝不删除原 value／空 class 属性差异。空 class 分析的另一处 baseParse 修正为 HTML parse，动态成员、DOM 观察及未知依赖继续阻断策略批准。工作台显示原始诊断与初始控件值状态。生成／修复 Prompt 模板、SSM、预算和阈值未改，没有有限键兼容层、手工产物补丁或新增互操作功能。

最终独立重放 `2026-11-17_modular_product_filter_contract_replay_v4` 封存 21 payload：从冻结 revision 2 执行 11 个限定动作，初始及动作后控件值均一致，双端共 24 条商品列表预期符合。但静态 fail、严格 DOM 结构 fail、整体交互 fail，编译运行／源基准／视觉 pass，最终 passed=false；原请求空动作的 not_run 不回填，不算新的迁移成功或独立测试样本。v1 为环境拦截浏览器的未完成现场；v2 在错误场景断言处退出；v3 保留错误预期下的完整结果。v4 按源名称排序和 clear 保留排序的契约修正夹具预期后重新验证，未为适配夹具修改源／目标代码。

稳定实现最终验证：新增专项 **11 项通过（33.120 秒）**；完整模块回归 `python -m unittest discover -s migration_system/tests -p 'test_modular*.py' -v` **102 项通过（671.729 秒）**，包含专项、冻结 ExpenseTracker 实际规则闭环和真实临时浏览器／工作台；原共享方法接口回归 **16 项通过（463.020 秒）**。前端 TypeScript／Vite 构建通过、Node **22 项通过**。这些工程测试不相加成迁移样本分母，根目录其他套件没有全量重跑。初次专项 6 项失败来自新模块相对 require 根目录错误，修正后独立及完整回归均通过；首次受限环境中的模块运行浏览器被拦截，已中止并在获准的隔离浏览器环境重新完整运行，未把中间失败记成成功。

47 个冻结 payload、21 个重放 payload、当前实现指纹，以及原 45 个任务文件和源输入共 46 个原件核验不变。Notebook 已追加，JSON／13 个唯一单元 ID 校验通过。本轮无真实模型调用、LangSmith 上传、真实数据库写入、commit／push。详见 [公开键契约及控件检查记录](PUBLIC_KEY_CONTRACT_20261117.md)。部署仅需重启 API／migration-worker 并刷新，无数据库升级；该样本仍缺少完整公开键能力，不建议继续付费复跑。

## 2026-11-17：源模板 HTML 空元素解析与可定位错误提示

原任务 `3d3d69c7760045e1bd0c741f7cf3638b`（InvoiceLineEditor）在模型调用前被阻断，模型 0 次、Tokens 0。原因是新浏览器评估入口使用不含 HTML 平台规则的 `compiler-dom.baseParse`，将合法 `<input>` 误判为缺少结束标签；不是源 Vue 已被证明有错，也不是浏览器未安装或模型失败。本轮仅修正该入口为 `compiler-dom.parse`，San 目标解析、SSM、Prompt、阈值、模型预算和用户配置不变，没有删除适配层。

补齐 input／img／br／hr／wbr 普通与自闭合写法、兄弟节点、真正缺失／错配结束标签、脚本语法错误、含 emoji 的 UTF-16 行列、诊断来源边界、临时数据库图阻断及真实工作台／双端浏览器测试。真正不完整的非空标签仍在生成前阻断，不能通过忽略解析错误放行。源模板／SFC／脚本错误分别记录固定代码、位置精度和有限片段，Python 根据当前上传源码重算位置和片段；工作台以转义文本显示具体错误及零模型调用状态。LangSmith 不上传这些源码片段，历史报告没有诊断时不补造。

先复制原 request、failure 和源输入，共三个历史文件。修复前／后证据分别为 `2026-11-17_modular_source_void_elements_preflight_v1`／`v2`；同一源码 SHA-256 `9b50005a20314dd9c1f52db9496c6092d8f2838958955be0fa0350db7c77a8df` 从 blocked 变为 completed。v2 单独封存 10 个 payload，核验实现指纹及三个历史原件不变。离线工具不启动渲染浏览器、不调用模型、不改真实数据库或任务；这个 completed 只表示源预检查通过，没有生成 San，不是该样本迁移质量通过。

最终新增专项 **12 项通过（33.895 秒）**；完整模块回归 `python -m unittest discover -s migration_system/tests -p 'test_modular*.py' -v` **91 项通过（241.352 秒）**，含冻结 ExpenseTracker 初始响应完整图、候选保护及真实浏览器回归。前端 TypeScript／Vite 构建通过，Node 前端测试 **22 项通过**。专项已包含在模块回归，不能相加当作迁移样本数。本轮未重跑根目录旧流水线全套，其上一轮结果保留原记录。

开发中空元素浏览器夹具最初混入 input 静态 value 的 Vue 属性／San 控件属性表示差异，导致一项失败；随后改用 placeholder 隔离本次解析目标，最终专项重新全部通过。未修改 DOM 比较规则来掩盖该独立差异，未把中间运行写成全通过。

说明和重放命令见 [源模板解析修复](SOURCE_TEMPLATE_PARSING.md)，Notebook 已追加本节。前端 dist 已构建；部署重启 API 与 migration-worker，刷新后新建任务即可，无数据库升级。原任务失败和零费用记录不变；本轮真实模型调用 0、LangSmith 上传 0，无 commit／push。

## 2026-11-17：初始生成语法、拒绝反馈和规则调度闭环

原任务 `b2a59e959191487fa4c3acbe945f04cb` 的失败与 80802 Tokens 原样保留。本轮没有真实模型调用、LangSmith 上传或真实业务队列／数据库更新。先冻结 29 个任务文件和源输入，共 30 个，再使用本次初始生成而非挑选已通过候选进行重放。

修改包括有来源证明的缺失 option、受限多处括号／方法逗号恢复；语法专用消息携带同父版本被拒绝尝试的哈希／原因／实际诊断；完全相同修复 messages 在模型调用前阻断。生成 Prompt 及旧语义 Prompt 模板未改；修复预算／Token 停止线／阈值未增减。完整边界见 [闭环补齐记录](SYNTAX_CLOSURE_20261117.md)。

语法解除后完整路径又发现字符串 CSS 包络、非 San watcher 配置，以及 `missing_watch_migration` 没有调度到有界规则的遗漏。本轮在共享 CJS 与 `RepairStage._deterministic_repair_plan` 同时补齐来源匹配规则和诊断→修复映射。浅 watcher、immediate、未知回调／启动副作用、复杂 CSS 或不同业务操作数仍拒绝推测。

最终语法证据 `2026-11-17_modular_expense_tracker_syntax_closure_v3`：四个冻结 revision 均通过语法检查，36 个 payload 单独封存。最终语义证据 [semantic_closure_v3 报告](../data/experiments/evaluator_calibration/2026-11-17_modular_expense_tracker_semantic_closure_v3/REPORT.md)：从初始 revision 0 的语法规则输出出发，总诊断 9→0；编译运行／源基准／静态／结构／视觉全部通过，SSM／San、原始与有效 DOM、UI 均 100%，SSIM 1、不同像素 0；额外 15 步交互全部通过。辅助源／目标 AST 仍 96.10%，不改指标或阈值。规则幂等、候选门控接受，新目录封存 62 个 payload；原任务仍失败，原空动作仍 not_run。

中间证据全部保留：syntax v1 为旧规则基线，v2 为未修完第四候选的中间版本；semantic v1／v2 静态仍剩 3／2 条，不计成通过。浏览器在受限环境启动失败也不计成组件质量结论，最终真实浏览器测试在临时隔离 context 完成。

专项语法／反馈测试 24 项通过（53.290 秒）；共享语义／实际调度／原生 San 测试最终 20 项通过（75.513 秒）；原流水线回归 78 项通过（383.318 秒）。最终完整模块回归 `python -m unittest discover -s migration_system/tests -p 'test_modular*.py' -v`：79 项通过（490.876 秒），包含上述语法专项与新增初始响应完整图测试。这些是有重叠的工程用例，不相加当作迁移样本数量或独立成功率。

新增 `test_modular_frozen_closure.py` 在临时数据库中注入冻结初始生成响应与 SSM，实际执行 LangGraph、解析器、共享验证／规则、候选门控和真实浏览器。原 3 轮修复额度不增加，最终通过全部维度及 15 个动作；生成响应为一次明确的测试替代，之后没有模型修复调用，所有修复 revision 都来自实际规则。未使用测试替代的质量分数。未知调用、重复请求、幂等、历史失败不回填等保护同时通过模块回归。

部署要重启 API 与 migration-worker，新建任务绑定新实现；不恢复旧任务，不改原源码或手工页。离线已记录响应的图回归不能替代新的真实模型迁移质量验证。

## 后续：语法之后的事件、生命周期与 DOM 闭环

在上一节语法修复的基础上继续处理同一冻结任务，不调用模型。输入固定为原接受 revision 1 的语法修正候选 `6b513daf6bb3e8a12738516f01d2c8b34bd0be6f675171dee84f1fea2065438a`；原任务、Vue、原 San、费用账本及手工页面不修改。

诊断发现：Enter 键事件旧规则已经能修，但在编译失败时无法有效运行；旧类名规则覆盖对象映射，漏掉字符串引用与静态类拼接无空格；样式对象的单位拼接与 CSS 插值不能对应；mounted 阶段规则把已有 watcher 误当成 mounted 动作，漏掉一次加载移位。共享 `class_binding_semantics.cjs`、`source_render_dependency_semantics.cjs`、`source_phase_semantics.cjs` 分别补齐有边界的证明与修复，事件仍复用原 `source_dom_semantics.cjs`。

规则按源码、元素路径、循环／条件作用域及 AST 验证，不看组件名。数值样式叶方法允许恢复错误扩展的源公开签名，再隔离为显式依赖的私有模板方法；有其他脚本／事件引用、多模板根、单位／参数／体变化、未知调用或副作用则不猜测。类名只证明字面分隔符，合法拼接不误报；未知表示保留 review，不冒充完整类型等价。watcher 回调、字段、选项和原挂载调用必须可匹配，且无其他早期／未知启动效应。详细条件见 [语义闭环说明](SEMANTIC_REPAIR.md)。本轮生成、语义修复及语法专用 Prompt 都未再修改，SSM、阈值和调用预算不变。

原任务 `5c2fc8916fcd4b8bb65f32ea28e20488` 仍为失败及 175512 Tokens。离线规则候选 `9b8be8e3a0adcd7bd1f0b03246601b21441954a281b281ad31acea542fd1e34f` 静态错误从当前检查的 7 项降至 0；编译运行、源基准、静态、模板结构、原始／有效 DOM、视觉通过，原始 DOM／SSM 结构 100%、UI 100%、SSIM 1、不同像素 0。候选门控 strict_improvement 接受，重复运行规则字节不变。另加 15 步诊断交互全部通过（非 Enter、Enter、收支、过滤、主题、删除），不回填历史 not_run。

辅助源 Vue／目标模板 AST 投影保留 96.10%，三个差异为 Vue `binding:key` 与 San 循环内 trackby 的表示位置；未把该辅助指标改为 100%，未改投影公式或阈值。最终 56 个新 payload 哈希与实现指纹、原任务 24 个文件及源输入共 25 文件不变均核验，Notebook JSON／10 个唯一单元 ID 校验通过。证据说明 REPORT.md 在生成清单后补写，不包含在 56 个 payload 内。

最终证据为 `data/experiments/evaluator_calibration/2026-11-16_modular_expense_tracker_semantic_replay_v3`，v1／v2 保留中间实现及测试副本。先验证／冻结上一轮 30 个 payload，再写新候选、实现、原始快照、截图和清单，不更新数据库。本轮模型调用 0、LangSmith 上传 0，无 commit／push；不算独立测试或新增模型成功样本。

最终验证分别执行：新增规则专项 **16 项通过，41.386 秒**；模块回归 `test_modular*.py` **70 项通过，320.199 秒**；旧 TaskManager 冻结失败闭环专项独立复测 **1 项通过，186.200 秒**。原生 San 验证公开数值方法／模板随字段更新，以及先注册 watcher、再只加载一次；反例覆盖错误单位、业务体改动、未知调用、脚本引用、别名／作用域、即时或重复 watcher、合法类名拼接不误报等。各套件有重复覆盖，不能相加当迁移样本数。

开发中一次合并运行 114 项有 3 项失败，没有作为完整通过证据：两项来自尚未修正的测试夹具（原生 San 根结构假设、替换误伤方法签名），另一项为与修改过程重叠的旧样本诊断计数不一致，稳定实现上的独立复测通过；后续新增 watcher 原生测试已加超时／显式结束，不遗留等待进程。以上最终三组重新运行结果独立记录，不声称根目录全部测试已在最终指纹下一次完整通过。部署只需重启 API／真实 Worker 并新建任务，无数据库升级；真实模型端到端效果仍待新运行验证。

## 补充：ExpenseTracker 语法优先闭环

原任务 `5c2fc8916fcd4b8bb65f32ea28e20488` 停止于 `model_usage_stop_reached`：3 次模型调用，已知 Tokens 175512。源文件哈希 `47995c773b5698e5f4fda5b5e854b27648c3b1e030a845ab19790930ad564736`。根因不是已证明 Vue 错误，而是目标代码将 s-for 写成伪标签，前两轮脚本还缺对象方法分隔逗号；编译适配层泛化报错且语义分析级联，未形成语法优先闭环。

新增 `target_syntax_first_v1`：SFC／Babel／San 解析诊断保留位置与片段；未知精度明确标注。先解析再调用旧语义验证器，语法失败不把 not_run 视觉检查当成 visual_mismatch。新增源码匹配的单子元素循环属性规则和 Babel AST 确认的相邻对象方法逗号规则；不按组件名特判，不补造丢失元素。规则无效或被拒绝时使用新增的聚焦语法修复消息，避免重复注入完整 SSM。旧生成 Prompt 和语义修复 Prompt 入口未修改，实际新增了语法专用消息与路由。预算和阈值均未增加。

候选仍复测：语法失败时记录局部进展；语法首次通过后允许进入此前未执行的语义检查，不把新可观察错误当成回退。原通过维度／源基准保护不取消，语义阶段的新错误保护不变。详细范围与命令见 [语法闭环说明](SYNTAX_REPAIR.md)。

离线工具先冻结历史原件再回放；最终证据 `data/experiments/evaluator_calibration/2026-11-16_modular_expense_tracker_syntax_replay_v4`。初始版语法诊断由 10 降至 3，因缺少 option 子元素而继续阻断；原第 1、2 轮产物经规则后分别从 10／9 降至 0，可运行浏览器，但静态语义和 DOM 仍失败，生命周期／事件／渲染依赖及第 2 轮的隐藏依赖错误继续保留。未执行额外代表动作，不把原 not_run 改为通过。

原 24 个任务文件及源输入共 25 文件在回放前后核对，历史状态／费用／产物未改写。首次 v1 因沙箱内浏览器启动超时中断，保留未完成说明；v2／v3 为中间完整证据，v4 对应最终位置精度实现。本轮新增模型调用 0，无 LangSmith 上传、无 paid rerun、无 commit／push。

最终验证：`python -m unittest discover -s migration_system/tests -p 'test_modular*.py' -v` **70 项通过，166.829 秒**，包含新增语法专项 16 项、原评估器／策略／真实浏览器／候选保护／账本及前端提交回归。仅指模块工程测试，不是 70 个真实迁移样本，也不是重新跑过最初全部系统套件。先前沙箱内浏览器超时，以及一次并行运行的前端等待超时，均未计入通过；独立重试后可运行。新增 San 非法表达式用例最初被外层 Vue 解析器提前拦截，后改为确实进入 San 事件表达式解析器的反例，未放宽生产解析规则。

最终 30 个证据 payload 哈希及当前实现指纹均核验；Notebook 9 个单元 JSON／唯一 ID 校验通过。对初始版规则候选构造聚焦消息（未发送）：旧第一次修复消息总字符 234771，新语法消息 30618；这是字符数对比，不是 Token 数或账单节省证明。尚未执行新 Prompt 的真实模型效果验证。剩余语义／DOM 问题继续保留为后续工作，不以调高预算或离线语法成功宣称已全部修复。

## 请求与范围

用户确认 0006 升级和网页后，要求按开题报告连续完成系统模块，不再每完成一个小模块就暂停人工交接；密钥和外部资源集中登记，开发完成后补充。本次没有修改开题报告或用互操作扩展任务。

核对了开题报告原文的研究内容 1.1—1.4、关键问题及目标，并参照既有实验审计与 r3 整合方案。项目仍采用独立 `migration_system`，旧实验流水线、SSM、人工测试页面、原 Vue、Notebook 和快照不修改。

## 交付代码

- 真实任务持久化、API、独立 worker 与 LangGraph 节点／条件边；数据库 0007 只增表。
- 真实 SSM、统一生成和 few-shot、Qwen 单次 HTTPS 调用及原始响应／usage 账本。
- 旧校验／规则／修复 Prompt 的只读版本适配，新 SSM／目标 San 模板 AST 和 DOM 有序 TED。
- Puppeteer 双端新 context、受控渲染、截图、关键样式、代表动作、均匀窗口 SSIM、不同像素率与热图。
- 同口径候选复测、原通过维度保护、新错误保护、无改善拒绝、终态报告和人工反馈。
- 显式 LangSmith 摘要追踪；训练数据构建、PEFT LoRA 训练、本地 adapter 推理；可选本地视觉嵌入。
- 真实工作台默认页签，开发夹具／SSM 历史仍保留；代码、图片、完整记录下载和人工台账。
- 独立 Node 依赖锁，Python 51 项运行时锁重新解析，训练大依赖另行配置。

完整路径、语义和部署见 [系统指南](SYSTEM_GUIDE.md)，待补密钥／资源见 [配置清单](SETUP_PENDING.md)。包仍为开发版本，不以改版本号宣称生产验收。

## 协议与证据边界

新 `modular-migration-v1` 与既有 G1—G3、正式／探索性实验分开。次数／输出额度／已知用量停止线不是严格输入计数或账单上限。旧 G3 的上界批准仍不自动放行，旧冻结请求不改写。

通过代表给定 props、给定场景和新指标阈值，不代表任意公开键、事件共享、异常阶段等问题已全面证明，也不能直接报告论文总体正确率。默认 few-shot 两例为自建开发演示，不是从测试集取答案；研究 corpus 和 LoRA 效果另需验证。

现有实际库通过只读 SQLite 查询确认为 0006，源输入三条。没有对该库执行 init-db、入队或写反馈。测试全部使用临时数据库、临时产物或固定本地组件；浏览器校准不使用现有用户会话。

## 内部验证

开发过程中曾发现并修正新表混入旧 metadata 的建库问题、评估页默认 favicon 的伪基准告警、目标运行异常被错分为设施失败等问题。没有删除源组件警告或降低通过阈值。全套回归与收口专项分别执行并保存独立日志；先前边开发边运行产生的绑定漂移不作为最终通过证据。

完整回归命令 `python -m unittest discover -s migration_system/tests -v`：**330 项通过，595.297 秒**，日志在本机忽略的 `migration_system/var/modular-verified-tests.log`。原 P1 契约 **40 项通过**；前端 Node **22 项通过**，像素校准 Node **1 项通过**；TypeScript 检查与 Vite 构建通过。

在完整运行期间及随后进一步补充了嵌套 San 模板块解析、被拒绝规则转模型修复、规则轮数不占模型调用额度、越限收据不能重放放行等专项。当前模块专项 `test_modular*.py` **32 项通过，59.724 秒**，日志 `var/modular-current-tests.log`；训练数据专项 **3 项通过，0.666 秒**。完整套件当次为 330 项，当前测试收集为 333 项，新增用例已包含在收口专项中；没有声称以同一命令一次跑过全部 333 项。专项与完整套件有重叠，不把次数相加当独立样本数，更不是迁移正确率分母。

规则候选被拒绝后，同一接受父版本不再重复提交相同规则结果，而转模型修复；模型调用额度按实际登记调用数计算，规则轮次不会占掉调用名额。超过每次输出上限的响应保留实际用量并阻断，重放收据仍阻断，不能借恢复绕过检查。这两项均有正例／保护测试。

已单独验证：真实 Puppeteer 静态同图、已知颜色差异、目标运行异常、真实 SSM／静态校验／按钮交互；真实 Vue 前端→Flask→一次性 SQLite 提交。浏览器最终解析器专项 **4 项通过，57.294 秒**。包已通过隔离构建后以 editable 安装，未手改 egg-info。只读 `system-status` 当前仅报告模型网络未开启、模型 key 缺失；这符合本轮不调用外部模型的要求。

## 未执行

没有云模型调用、LangSmith 远程上传、模型权重下载、LoRA 训练或真实模型效果验收；没有复跑历史 30 项／独立测试，也没有 commit 或 push。缺少资源的项目保持明确待验证，不用模拟数值补齐论文指标。

## 首次真实提交后的适配修复：CommonJS 源导出

用户启用模型网络并提交 `DeliveryPhaseCard.vue` 后，任务 `3a5205caedf0413493256822a1928be9` 在 preflight 以 `unsupported_source_sfc` 阻断，模型开始／未知调用／已知 Tokens 均为 0。只读核对上传文件与仓库原样本 SHA-256 相同：`2a057ec6591b35d3044b9b77106e849ccea48e0ac407ab39d34d7e37fceda16b`；不是上传不完整，也不是生成或修复失败。

根因：新浏览器适配器只接收 `export default`，但旧数据集合法 Options API 源码使用 `module.exports = { ... }`。在 `browser/evaluate.mjs` 的源导出识别处补充单一顶层 CommonJS Options 对象；仅在隔离浏览器内提供模块作用域，源码不在 Node 执行、不修改上传文件／原数据集，也不修改旧阻断记录。混合导出、重复导出、CommonJS 工厂调用、外部 import 继续阻断。新增预检正反例和真实浏览器点击更新测试；离线测试夹具强制关闭网络，避免用户本地开启配置影响测试或授予真实调用权限。

旧任务保持失败时的绑定；部署此修复需重启 API 与 `migration-worker`，刷新网页并新建任务，不能将旧冻结请求改写为新实现。该修复属于评估源加载适配层，不是 Prompt 调整；不降低质量阈值，不代表组件迁移已通过。

本次验证：`AlgorithmTests + ModularTests + SafetyTests` 共 **29 项通过，26.691 秒**；`BrowserCalibrationTests` 共 **5 项通过，66.388 秒**（包含 CommonJS 源作用域／点击、既有 ESM 同图、颜色差异、真实 SSM＋静态＋交互和目标异常分流）。工具沙箱内浏览器启动曾阻断；获准在沙箱外使用独立临时浏览器运行后五项均通过，没有关闭 Chromium 沙箱或借用用户会话。Notebook JSON 与六个单元 ID 校验通过。以上不涉及云模型调用。修复后 `browser/evaluate.mjs` SHA-256：`823b24ed09cb3fb6ad8ecef17b44735c9b50068871bf0cdf932849762b84309b`；旧失败文件哈希仍为 `22b4ec17f68a0b029baa2f4df0c97585de9854c80d97fd03acb1fd0d28c0a0d6`。原 `verification_20261116.json` 保留原开发验收时的指纹，不冒充本次修复后的指纹。

## FocusCard：新旧评估对照及离线校准

用户任务 `f3cf07b0c7e5462aaf1b1cd5a781b37a` 已真实调用模型 3 次、已知 Tokens 41391，原状态 `failed / repair_budget_exhausted`。最终接受产物是第 1 轮（SHA-256 `0ced63ec865d38bedf3cdc4d5a102780d35d48684639af75900675f69decaced`），静态 class 检查失败、新 SSM／San 结构 57.14%，但实际 DOM 和视觉均 100%。不是所有失败都应继续通过模型修复。

经只读原产物复核，修正了三处通用检查问题：旧共享 `class_binding_semantics.cjs` 在先验证原始 token 边界后归一化条件字符串类名空白；新浏览器 AST 投影按 San 表达式类型处理整段三元插值、恢复合并 class 的固定 token，并在合并相邻文本后归一化空白；样式路径改为元素兄弟序号，不受缩进文本／注释影响。没有删除文本、条件或真实节点差异。结构投影升为 v2，阈值、TED 代价和 UI 配方不变；结构路径／标签差异随评估传给诊断，避免只给分数。旧依赖指纹新增 `.cjs`／`.js`，防止 Node 语义检查器变化不被绑定识别。

新增只读脚本 `scripts/replay_evaluator_compatibility.py`。它不构造模型客户端或恢复任务；核对历史文件哈希，对照旧验证器直接调用／新适配层调用、旧 DOM 阶段、新 AST 和真实浏览器。新建证据目录拒绝覆盖，不重绑原任务。原产物不变时，当前静态语义通过，SSM／San 与源／San AST TED 均为 0，实际 DOM 100%、UI 100%；旧验证器直接调用与适配层结果一致；旧 `VisualEvalStage` DOM／文本相似度也均为 100%。另行补充开始／停止两次点击，代表交互通过，不回填原报告中的 `not_run`。

完整证据在 [校准报告](../data/experiments/evaluator_calibration/2026-11-16_modular_focus_card_evaluator_replay_v1/REPORT.md)。本轮修复／重评新增模型调用 0，未改变生成或修复 Prompt、原源码或产物。原任务状态和 41391 Tokens 保留；离线重评通过不是新的模型迁移成功样本，更不是全量旧实验等价或独立测试证据。原 `verification_20261116.json` 是此前开发验收记录，不更新成当前指纹。

收口时补充了多 token 源 class 键内部空白归一化，并增加原生 San 状态正例；最终实现重新离线重评，结果相同、原报告哈希仍未变。最终证据在 [v2 收口报告](../data/experiments/evaluator_calibration/2026-11-16_modular_focus_card_evaluator_replay_v2/REPORT.md)；v1 保留为首次对照，不覆盖其实现指纹。共核对 46 条原历史文件／输入记录（含重复引用），每个新目录脚本生成的 7 个文件哈希另行校验。

本轮原流水线回归 `python -m unittest discover -s tests -p test_migration_pipeline_regressions.py -v`：**78 项通过，153.477 秒**。随后多 token 边界收口后重跑共享 class 专项 `test_class_binding_closure_v1.py`：**28 项通过，116.818 秒**。正反例覆盖合法条件字符串空白、多 token 类名、错误条件、错误 token、丢失条件、类名粘连、源作用域／注册不匹配、未知表达式、分析器失败不能放行、候选回退和原冻结产物。新 AST 反例保留丢失静态 class、字面文本、节点、标签和事件差异；浏览器用缩进版目标验证 DOM／样式和两次点击一致。次数不与历史专项相加当迁移样本或全量系统重跑证据。

最终收口实现的模块专项 `python -m unittest discover -s migration_system/tests -p 'test_modular*.py' -v`：**41 项通过，136.497 秒**，包含实际隔离浏览器和工作台到临时数据库提交；云模型为明确测试客户端或不调用，未触及真实业务队列。首次同专项 41 项、126.284 秒的结果保留为中间验证，不与收口重复计数。Notebook 仍为工程记录，原报告／两次重评文件清单均完成哈希核验。

## 2026-12-04：70 项开发回归的生成缺陷通用修复检查点

这是同一批开发组件的离线修复验证，不是新的独立测试率，也不是新一批模型生成结果。

- v42 冻结实现的相关完整测试为 **469/469**；68 个已知产物重放为 **65/68**，历史 51 个通过项全部保留。证据：`experiment_runs/generation_repairs_v7_20261201/progress_11`。这份全量结果只绑定 v42，不自动代表之后的代码。
- 在真实生成的自动刷新方法中额外发现连续 `await` 丢失：原本依次等待的加载操作被零延时 Promise 包装改成直接启动，初始截图未覆盖此分支。已将通用检测、实际 repair 调度与独立重验接入生产代码，新增 `source_async_sequential_wait_not_landed`，完整匹配现有 Target 调用方后恢复等待顺序、catch/finally、返回与拒绝行为，不替换被调用业务方法。
- v44 生产接入专项 **28/28**，包含既有并发等待、延迟续体及新增顺序等待的真实浏览器正反例。六个实际异步调用方均被覆盖；引擎 110 个文件哈希匹配，运行时不依赖仓库外部源码。当前 v44 尚未完成新一轮相关完整测试和全量重放，不能借用 v42 全量结论。
- 监听回调参数／注册位置的隔离规则 **7 项通过**，尚未接入生产；数组原地更新验证确认同引用 `force` 写回不足以表达插入／删除，准确 SPLICE 通知与别名通知的 **4 项能力测试通过**，也尚未完成通用 AST 发射接入。
- 对存储异常后的渲染中止进行了公共 San Data 观察接口验证：平坦根组件案例通过；父子表单案例还要求条件指令读取已提交的视图条件。父子案例目前 **2 项正反例通过**，仅是隔离能力证据，仍需通用条件快照发射、完整源边界证明与生产入口接入。未使用私有 San 字段、替换 Data 方法或公开实例代理，不能据这些小案例宣称所有复杂组件已修复。

v44 生产接入的代码、回放、哈希与已执行 Notebook 位于 `experiment_runs/generation_repairs_v7_20261201/sequential_async_v44_production_review`；其余隔离阶段分别记录在 `primitive_watch_v43_staging_review`、`root_array_identity_v45_splice_closed`、`deferred_render_v46_capability` 和 `deferred_render_v47_condition_closed`。原失败及中间不通过结果均保留。

### v52：内部缓存判定与失败后按组件恢复渲染

- 已接入真实静态校验入口的只读通用判定：对普通 JSON 初始存储，重新解析 Source／Target，证明完整父组件方法一致、无模板／传递 computed／watch 读取、无根引用逃逸及更深层别名修改，再按方法体位置和 SHA-256 排除不需要界面通知的原地写入。不修改生成业务代码，不替代方法语义、编译、结构或视觉检查，也不宣称任意外部观察者等价。
- 真实 `analytics_dashboard` 的 `dataCache` 三个方法和 `eventHistory` 一个方法满足上述证明；其四条 `nested_state_mutation` 消除，**`watch_registration_not_in_lifecycle` 仍阻断**。新添加的界面、传递 helper、computed、watch 读取，以及 `this.cache`／`$data`／实例逃逸等反例仍保持严格检查。同名子组件方法不能借用父组件证明。
- 父子渲染队列仍在隔离验证：监听失败后，子组件单独更新不再释放父组件挂起的渲染；明确给出完整渲染依赖时，无关字段也不会释放挂起渲染。通用条件快照语法已覆盖实际剩余 3 项的 **19 个组件定义、15 个条件**，但这不等于完整源边界证明或生产接入，不能据此放行剩余监听错误。
- 当前实现的专项测试 **48/48**；3 项真实产物重放完成，3 项仍未通过，未覆盖或重写历史结果。内置引擎 **112 个文件**哈希匹配，运行时仍不依赖父目录实验源码。当前实现尚无新的全量 68 项／完整相关测试结论，不能沿用 v42 的 65/68 作为当前结果。

证据与已执行 Notebook：`experiment_runs/generation_repairs_v7_20261201/observer_store_v52_review`；专项回归：`observer_store_v52_closed`；真实重放：`frontend_v52_remaining_three`。父组件错误释放、模板实例读取误判，以及一次测试筛选字段错误的中间不通过收据均保留，没有改写成通过。

### v54：组件树读取边界与原生监听异常恢复

内部缓存判定进一步检查整个 Source／Target 脚本和内联模板：子组件经 `$parent`／`$root` 等实例入口读取父缓存时，不再被判为无响应式读取方；外部模块或不透明实例发现也不自动豁免。同名但完全独立的子组件 data 仍不混为父状态。新增两条真实反例先失败，再完成修正；**54 项专项回归全部通过**，剩余 3 项重放结论不变，分析面板仍因监听注册阻断。

原生 San watch 与渲染观察器的安装顺序已做浏览器正反例验证；额外发现当前 Vue 浏览器错误策略在报告回调异常后推进旧值、但中止排队渲染，恢复时相同值不应重复执行该回调。新的原生基本值监听队列 **2 项能力测试通过**，仍在隔离阶段，没有用这两个小案例放行所有 watcher／祖先错误策略或共享状态。

证据与已执行 Notebook：`experiment_runs/generation_repairs_v7_20261201/observer_store_v54_review`；原生队列：`native_primitive_render_v53_closed`。发现组件树读取边界后主动中止了尚未完成的 `composed_tests_v52` 和 `full_known_corpus_gate_v52`，终止原因、部分日志及已完成 5 项产物保留；两者**都不是完整通过结果**。当前 v54 仍需完整相关回归与全量已知产物重放，下一批 70 项尚未开始。

剩余 TaskManager、MonitoringDashboard、AnalyticsDashboard 的 watch／共享状态问题继续处理；阈值、修复预算、原源码与历史任务记录均未放宽或覆盖。本轮模型调用和云库写入均为 0，**下一批 70 项真实模型任务尚未启动**。

### v60／v62：数值循环与不生效的类名绑定

实际生成的内联 SVG 中出现 `s-for="i in 5"`，San 不会按 Vue 的数值循环生成 1..5；活动／状态／趋势标签还出现不生效的 `s-class`。这些是生成产物缺陷，不是数据库问题。新增规则按源注册组件、元素路径和祖先作用域证明对应关系，物理修复数值序列和类名绑定，不修改 Vue 源码、不重编译整份组件、不屏蔽 DOM 差异、不降低评估阈值。

类名规则保留独立条件、零值分支、静态类名和数组内字面类名；动态数组成员使用与 Vue 一致的字符串／嵌套数组／真值对象键归一化，响应式参数在模板中显式传入。新鲜校验检查源、组件、元素、辅助方法体及实参；未知调用、作用域不匹配、原有类名不匹配、原生绑定遮蔽或辅助方法漂移仍报错。已接入现有校验器和修复调度，生成／修复共享约束升至 `san-shared-generation-repair-v16`。

当前 v62 专项 **30/30** 通过；观察器暂存能力专项 **14/14** 通过，但尚未接入生产。真实组件的类名对照已覆盖原先缺失的活动、状态和趋势标签。观察器用例单独等待源本来存在的 800ms 启动请求后点击，明确保留其他子组件的原始 DOM 差异，不能用局部观察器通过冒充整组件等价。生产浏览器采样未变。首次红例及先前完整测试的失败记录保留。

三个剩余组件已重放：类名／数值循环诊断清除；`analytics_dashboard` 仍为观察器未注册，`TaskManager`／`MonitoringDashboard` 仍有观察器及共享对象更新问题，后者也仍有视觉差异。没有把这三项改记为通过。证据与已执行 Notebook 见 [v62 冻结记录](../experiment_runs/generation_repairs_v7_20261201/literal_class_v62_review/summary.json) 和 [Notebook](../experiment_runs/generation_repairs_v7_20261201/literal_class_v62_review/review.ipynb)。v60 的 33 项通过是历史专项证据，不是当前版本完整回归结果。

本轮随后启动 `composed_tests_v62`（103 个相关模块）与 `full_known_corpus_gate_v62`（68 份已知产物，检查原有 51 项通过是否保留）；本段记录时仍在执行，未宣称完整回归通过。模型调用／云库访问均为 0，下一批 70 项真实模型任务尚未启动。

### v65：默认原始值观察器的生产接入与随机源对照

已将经暂存验证的布尔／字符串默认观察器修复接入正式校验、修复调度及模型响应后处理。入口为 `source_owned_primitive_watch.py/.cjs`；其余模块分别负责源回调／写入匹配、条件快照、依赖、作用域和完整产物再生成校验。全部位于独立 engine 内，清单 **124 个文件哈希一致**；生成组件仍只依赖 San，不新增 Vue 运行时、公开实例代理、导出／加载方式或用户配置，也不是整份源组件规则转换。

支持条件包括普通 JSON 状态、已证明的内部原始值写入、闭合调用／捕获、真实注册组件、两端一致的渲染根依赖，以及不会额外执行未知代码的原始值条件。注册早于观察器启动；验证 FIFO、合并、回调抛错前推进旧值、失败后的渲染恢复、清理与重复 SET 合并。子组件观察器／生命周期、未知副作用、原生数组勾选模型和 SPLICE 流不借此放行。暂存旧队列仅用于完整再生成的内部校验，不是第二条可任选的生产迁移路径。

当前生产专项 **36/36** 通过。完整产物必须重新生成匹配后才能剥离其自有运行时代码供内部缓存分析；四处缓存证明重新绑定实际方法体、字节位置和产物摘要。`analytics_dashboard` 的最新静态错误已清零；`TaskManager`／`MonitoringDashboard` 的深观察器和共享记录更新仍未解决，没有改记通过。证据及执行 Notebook 见 [v65 记录](../experiment_runs/generation_repairs_v7_20261201/owned_primitive_v65_review/summary.json) 与 [Notebook](../experiment_runs/generation_repairs_v7_20261201/owned_primitive_v65_review/review.ipynb)。

对尚存的结构失败另做源自对照：完全相同的 Vue 源码两次运行，原始 DOM TED 为 **84**；同一候选与源在只用于夹具的相同 Date／Math 输入下，原始 DOM TED 为 **0**。这证明必须区分未控制的随机／时间输入与生成缺陷，但不是生产质量通过或时钟行为等价证明。生产浏览器环境没有修改，原来的结构失败、原始树和不同文本均保留，没有过滤时间／随机文本或放宽阈值。

此前 v62 完整重放 **65/68**、原有 **51/51** 通过均保留。v62 全套 **576 项中 2 项失败** 是旧 v14 Prompt 版本断言；修订后相关模块已单独复核，原全套失败收据仍保留，没有伪称那次全套已绿。当前 v65 的 68 项完整重放已启动；当前版本完整回归尚未结束，下一批 70 项真实模型任务尚未启动。本轮模型调用、云库访问和 LangSmith 上传均为 0。

### v66／v67：属性字面量、颜色绑定与深层更新的专项证据（暂存，未接入生产）

进一步定位真实生成缺陷：注册子组件的源 `:height="300"` 被生成成 `height="300"`，而源数组形式 props 没有类型约束，目标却增加了字符串约束；另有颜色样式生成成不完整的 `{= ... }`，并未形成有效响应式绑定。暂存规则按实际源／目标注册关系、元素与祖先作用域、字面量类型、原生 DataTypes 绑定和样式操作数逐项匹配；数值／布尔字面量使用单向表达式，数组形式源 props 的目标凭空类型约束恢复为 `DataTypes.any`。目前颜色样式仅支持已证明的单属性颜色表达式，不猜测带单位尺寸或任意样式对象。

字面量／样式专项 **8/8** 通过。原始字符串数值确实触发 San 属性类型报错；隔离该报错后，不完整颜色绑定确实缺失背景。修复后的原始 DOM、实际属性值类型、初始红色及点击后的蓝色均对照真实 Vue 检查。还覆盖未注册组件、原生 DOM、类型／作用域／别名冲突、负零和重复执行。实际冻结产物的两处缺陷也已由同一规则识别，不使用组件名称分支。

多组件观察器另做 **4/4** 浏览器能力验证：回调抛错前推进旧值；失败后修改未被子组件界面读取的深层属性，不会误释放已暂停的更新；之后真正的子组件渲染变化才恢复。过宽路径订阅会真实复现错误发布，漏掉目标原生 computed 槽通知会留下旧内容，两类反例均保留。这仍需要完整源／目标路径推导、共享引用与 typed mutation 通知、生命周期／父子回调顺序和完整产物再生成证明，**不能凭这 4 项直接给 TaskManager 或 MonitoringDashboard 放行**。

两项实现均在 `experiment_runs` 暂存，当前生产 core 未改，正在执行的 v65 全量回归不受影响；下一步先等待其完成，再将字面量／样式规则置于完整观察器产物变换之前接入真实校验／修复调度。专项记录及执行 Notebook 见 [v66/v67 证据](../experiment_runs/generation_repairs_v7_20261201/binding_path_v66_v67_review_closed/summary.json) 和 [Notebook](../experiment_runs/generation_repairs_v7_20261201/binding_path_v66_v67_review_closed/review.ipynb)。先前红例及一次 Windows 路径过长导致未封存的归档保留，不冒充成功收据。模型调用、云库访问和新 70 项任务均为 0。

### v68：字面量／颜色绑定接入生产，完整观察器产物重新校验

v65 全部 68 份已知产物重放已经结束：接受产物 **65/68** 通过，语法 **68/68**、静态 **66/68**，原有 **51/51** 通过保持，原始输入及历史结果未变。这是冻结产物离线回归，不是新一次模型生成的通过率。

随后新增独立 engine 内的 `source_literal_binding_semantics.py/.cjs`，接入现有只读校验、确定性修复调度和每次模型响应后处理，顺序位于完整原始值观察器变换之前。对子组件的数值／布尔字面量保留类型，数组形式源 props 不凭一个样例发明字符串限制。颜色规则除源／目标注册、元素、作用域与操作数匹配外，还要求从源普通 JSON 数组、常量及完整根赋值证明内部有限合法十六进制颜色；未知动态颜色、原始引用外逃、实例反射等不自动改写。

无效 CSS 是必须保留的反例：Vue 按属性赋值可能保留旧的合法颜色，而 San 重写 style 文本可能清空它，不能仅因模板表达式相同就声称任意颜色等价。正反例检查了初始颜色、后续颜色、属性类型报错和失效颜色的历史行为，未降低任何质量阈值。

若已有完整观察器产物，新规则先重新验证其全部代码，只在已验证投影中修复局部绑定，之后重新生成并验证完整产物；运行时或源发生漂移时拒绝剥离与覆盖。生产入口、真实校验／修复调度及观察器兼容专项 **25/25** 通过。独立 engine 清单 **126 文件哈希匹配**，不从 `experiment_runs` 或系统目录外加载运行时源码，也不新增整体规则生成、Vue 运行时、实例代理或组件加载路径。

当前三个剩余组件再次重放：`analytics_dashboard` 静态无错误，仍保留随机／时间输入下的结构失败；`TaskManager`、`MonitoringDashboard` 仍有深监听和共享记录通知缺口，没有改记通过。记录及执行 Notebook 见 [v68 生产专项](../experiment_runs/generation_repairs_v7_20261201/literal_binding_v68_production_review/summary.json) 与 [Notebook](../experiment_runs/generation_repairs_v7_20261201/literal_binding_v68_production_review/review.ipynb)。先前 23 项通过属于未加颜色域边界的旧专项；后续一次错误调用暂存接口的红例也保留，以最终 25 项的匹配实现收据为准。

后续核验：`full_known_corpus_gate_v68` 已完整结束，接受产物 **65/68**、语法 **68/68**、静态 **66/68**，原有 **51/51** 通过保持。`composed_tests_v68` 完整执行 **631 项，4 项失败、0 错误**；四处旧断言仍期待已由 v65 修好的观察器诊断。保留原失败收据，将断言改为核验新的、已落地的 Source 观察器证明后，相关模块及原始值观察器控制共 **50/50** 通过（`owned_watch_expectations_v70_closed`）。这不是把原 631 项红例改成绿色，也不是当前新代码的完整回归结论。多组件深监听组仍只有暂存能力证据。

### v77：生成 getter 丢失 map 坐标投影的通用修复

实际 `MonitoringDashboard` 的面积图 getter 把源 `dataPoints.map((value,index)=>坐标)` 生成成了直接读取 `dataPoints`，导致 polygon 使用原始数值而非坐标对。此缺陷并非随机数造成。现有只读 getter 规则原先要求目标方法体完全匹配源，而且另一条依赖提升规则改变了辅助方法的参数，导致这类遗漏未能修复。

在独立 engine 的现有 `source_existing_computed_semantics.cjs` 中扩展通用判定：仅当**恰好一个源 map 投影被替换为接收者、其余 getter 完整匹配、源只读辅助方法及 computed 依赖图闭合**时补回。已提升的显式依赖参数按绑定替换后复核完整方法体，不把参数名当证明，不改写公开辅助方法或既有调用。无关的原生 Blob／Notification 业务操作不再让整份只读分析提前退出；选中的 getter 图内部仍禁止对象分配、写入和未知调用。新增诊断进入真实校验及修复调度，无需等待出现“computed 调用实例方法”错误才修复。标记过的无辅助方法 getter 也重新检查漂移，标记不是覆盖不一致代码的授权。

生产入口、动态长度 SVG 对照、完整方法匹配／漂移、未知对象／原生遮蔽等专项 **21/21** 通过；暂存阶段先前错误收据保留。相同随机种子与起始时钟的**暂存输入控制**下，实际图表两张 polygon 的坐标串修复后均与 Vue 一致；不同像素比例由约 **7.164% 降至 0.076%**，SSIM 由约 **0.99137 升至 0.99914**。原始 DOM 与所有差异保留，两次运行独立的时钟推进也保留；原始 TED 未保证单调改善，不把暂存输入控制或局部图表证明当成整组件质量通过。

三个剩余组件已完整重放（`frontend_v77_remaining_three`）：语法 **3/3**、静态 **1/3**，整组件仍 **0/3**，没有删除深监听／共享记录诊断。另一个真实浏览器反例表明，异常中止渲染后，新建数组不能立即成为子组件已提交的迭代订阅。v75 的失败收据保留；v78 暂存组区分属性值、数组迭代与 length 订阅，只在成功发布后更新依赖，两个五步交互对照通过，但**自动 Source 依赖推导、共享写入发射和完整生命周期组合尚未完成，未接入生产**。

证据及已执行的 8 单元 Notebook：[v77 记录](../experiment_runs/generation_repairs_v7_20261201/readonly_map_v77_review/summary.json)、[Notebook](../experiment_runs/generation_repairs_v7_20261201/readonly_map_v77_review/review.ipynb)。当前已启动 `composed_tests_v77` 完整相关回归和 `full_known_corpus_gate_v77` 全 68 份已知产物回放；本段写入时仍在执行，最终结论须读取各自收据。阈值、预算、原始 Vue、旧模型调用记录未变；本轮模型调用、云库访问及新 70 项任务均为 0。继续完成剩余真实生成缺陷，最终完整验证、冻结与 Worker 版本匹配后再启动下一批。

### v79：共享记录写入位置与通知路由的自动推导（暂存）

继续补齐实际未通过组件的共享记录缺口：按 Source／Target 完整方法体匹配，自动识别源普通状态数组 `.find()` 得到的局部记录、独立属性赋值及数组 push／splice；对源 push 被模型改成根数组 spread 赋值的情况，仅在其余完整方法匹配时提出物理恢复源 push 的修改。局部变量按绑定匹配，不使用组件名或业务方法名分支，不要求手工填写每条记录路径。实际 TaskManager 的状态／评论写入、MonitoringDashboard 的确认／解决告警写入均能产生对应提案。

最终专项 **5/5** 通过，包含自动写入位置与自动 owner 路由共同驱动原生 San 视图的真实浏览器正例，以及未经通知的原产物仍留下旧内容的反例。保留三份早期收据：首次方法体字符串表示不一致的失败、仅静态匹配通过但未验证完整执行的收据，以及浏览器暴露 AST 克隆丢失编辑范围的失败。修正后要求所有范围为有效整数、位于原 script 内且不重叠；不再把 SFC 解析器忽略的外围文本误认为方法已被修改。消费赋值结果、复合写入及未知写入契约仍拒绝，不借此宣称任意对象／外部调用等价。

该能力**尚未接入生产**：提案中的运行时尚未自动安装，程序捕获／原生绑定、普通对象图闭合、完整已提交渲染依赖、父子生命周期与异常队列组合、完整产物再生成仍待证明。生产 core 在本次暂存工作中保持不变，v77 完整回归继续执行，现有监听／共享记录阻断仍保留。证据与执行 Notebook：[v79 记录](../experiment_runs/generation_repairs_v7_20261201/owned_mutation_v79_review/summary.json)、[Notebook](../experiment_runs/generation_repairs_v7_20261201/owned_mutation_v79_review/review.ipynb)。

### v80／v81／v82：自动依赖计划、证明范围回归与条件提交

自动 Source 模板读取计划专项 **6/6** 通过，覆盖运行时实际选择的分支、普通成员读取、数组迭代与 length 的区分、循环局部别名，以及异常后仍保留上次成功渲染订阅。只依赖实参的格式化方法不在依赖计算中执行，并要求实际实参为标量；未知 computed、返回值参与条件判断的格式化调用、尚未支持的数组复制路径明确拒绝。实际 TaskManager 的 5 个子组件与 MonitoringDashboard 的 5 个子组件可以自动生成计划；其余 computed 等缺口不借用同名 data 的证明。

v77 的 68 项全量回放已结束，仍为 **65/68**、原有 **51/51** 通过保持。v77 完整测试进程后来消失，日志只有 **550 条通过和 1 条失败**，没有最终收据；保留原文件，不称作完整回归成功。核查该失败发现：v77 对已提升依赖参数的接纳确实扩大了旧 v16 getter 证明范围，**不能只解释为旧测试断言过时**。

v81 已将两类契约分离：旧 v16 对公开辅助方法形状的严格保护恢复，原失败反例不改断言即通过；map 修复使用独立 `source_owned_map_projection_getter_v81`，绑定既有目标辅助方法的完整指纹。真实校验报告、后续辅助方法保护及候选接受门禁均识别新契约；新契约不能替代旧证明，同名不同组件、指纹改变、仅更改标记文字或辅助方法计算都不自动放行。当前生产专项 **24/24** 与额外指纹专项 **3/3** 通过；当前 engine **126 文件哈希一致**，仍不依赖外部实验目录运行。

v82 将自动 Source 读取计划与现有 Target 条件快照能力组合。真实浏览器反例显示：即使通知路径已改为 ghost，San 原生 IfNode 仍会重新读取原始状态，导致监听抛错后原本应暂停的分支被提前显示；只在成功发布后更新条件快照，才能保持对应的 Vue 行为。正反两项对照 **2/2** 通过。此组合仅为暂存能力，不是整体组件转换器，不执行源组件方法，不新增 Vue 运行时、实例代理或组件加载路径；自动 hook 安装、Source／Target 模板一致性、普通对象／原生绑定闭合、computed 失效与完整产物再生成仍未完成，因此没有豁免 TaskManager 或 MonitoringDashboard 的监听／共享记录诊断。

证据及执行 Notebook：[v81/v82 记录](../experiment_runs/generation_repairs_v7_20261201/view_contract_v81_v82_review/summary.json)、[Notebook](../experiment_runs/generation_repairs_v7_20261201/view_contract_v81_v82_review/review.ipynb)。当前生产完整回归改为 `composed_v81_part1` 至 `part4`，按模块不重叠分组，最终须校验四份终态收据、完整用例覆盖、同一 core 及测试哈希后汇总；`full_known_corpus_gate_v81` 也已启动，本段写入时均尚未形成完整结论。旧 65/68 不作为当前 v81 的完整回放结果。本轮模型调用、云库访问和下一批 70 项真实生成仍为 0。

### v83／v84：正常渲染触发条件与真实产物组合诊断（未生产接入）

新增源回调的正常完成路径分析：仅当完整匹配的 Source／Target 方法图保证给自有 data 根字段写入新数组／对象，且父模板在成功渲染时始终读取该字段，才记录为正常路径的更新触发条件。条件分支写入、提前返回、隐藏分支中的读取、只读 props、状态与方法命名冲突、目标方法体不匹配均不提供该证明。实际 TaskManager 的 tasks 监听每次正常完成会新建 statistics 数组，而父模板始终读取 statistics；settings 监听没有因此获得同样证明。该结论不证明回调抛错、computed 缓存或子组件行为等价。

分析与原生浏览器组合共 **6/6** 通过。组合反例重点覆盖：首次深监听在写入统计数据后抛错，第二次父界面恢复统计更新，但子组件此前新建数组的迭代订阅尚未成功提交，因此子界面仍应保持暂停；直到替换子数组后才恢复。不能因父界面有“正常渲染触发条件”就整体释放所有子组件。

随后在 `experiment_runs/v84_diagnostic_owned_group_stage.cjs` 建立隔离组合诊断：只修改已有模型生成的 San 方法、监听登记、共享记录通知和已有 Target 条件快照，不新建 Source 对应的完整组件／模板／样式，不改变组件加载方式。组合诊断**明确使用尚未证明正确的父／图表宽依赖范围**，保留已有子监听／hook 但不认证其行为，所有输出均标注 `production_admission=false`、`diagnostic_waiver_allowed=false`；不被真实系统导入，不用于清除校验诊断，也不能部署为生产修复。

真实冻结产物的配置内流程诊断 **5/5** 通过：TaskManager 初始任务与完成状态切换、选中后添加评论、设置默认视图切换、新建窗口描述输入与关闭；MonitoringDashboard 确认与解决告警。检查的是对应可见视图与表单值，不是任意引用／公开 API 等价、全部交互或异常行为的证明。早期测试名中的 identity 措辞已在最终测试名中改为 view；旧收据保留，不用有限可见观察冒充反射级引用证明。

证据、明确标为 `DIAGNOSTIC_ONLY_UNPROVEN.san` 的规则生成诊断候选及执行 Notebook：[v83/v84 记录](../experiment_runs/generation_repairs_v7_20261201/anchor_diagnostic_v83_v84_review/summary.json)、[Notebook](../experiment_runs/generation_repairs_v7_20261201/anchor_diagnostic_v83_v84_review/review.ipynb)。原始文件哈希未变；测试使用换行归一化的文本，分别记录原文件及实际求值输入摘要，不声称两者逐字节相同。

生产仍停留于 v81，不借诊断流程通过给 TaskManager／MonitoringDashboard 放行。下一步要以精确的 Source 依赖／提交与 computed 失效证明替换宽依赖范围，补齐回调和子生命周期组合、普通对象与原生绑定闭合、完整产物再生成。后续四组生产回归均已结束，**137＋221＋131＋154＝643 项通过，112 个模块**；[完整覆盖审计](../experiment_runs/generation_repairs_v7_20261201/composed_v81_full_audit/summary.json) 核对了模块不重叠、每个实际执行用例 ID、无跳过、同一 core、测试及附加输入哈希。这是四次匹配实现的分组执行，不伪称单次未中断运行。

随后 v81 全量回放也完整结束：**65/68 接受产物通过，语法 68/68、静态 66/68，原有 51/51 通过保持**；原始输入及历史结果未变。剩余仍为 TaskManager、MonitoringDashboard 的监听／共享记录问题，以及 analytics_dashboard 未控制随机／时间输入时的结构差异。普通全量回放中 MonitoringDashboard 的随机曲线仍可能造成视觉失败，不能把先前相同种子／起始时钟的局部几何证明冒充生产视觉通过。接受修复候选不等于整组件迁移通过。

当前完整中间验证、剩余维度及执行 Notebook：[核验记录](../experiment_runs/generation_repairs_v7_20261201/v81_complete_intermediate_gates_closed/summary.json)、[Notebook](../experiment_runs/generation_repairs_v7_20261201/v81_complete_intermediate_gates_closed/review.ipynb)。首次中间归档的紧凑索引编号错误保留，在 closed 版本中改为仅索引实际归档的子集并逐项核对 SHA-256；原测试／回放收据没有被修改。这里的 65/68 是已知产物离线重放，不是新模型生成或独立测试的成功率；本轮模型调用、云库访问及下一批真实 70 项仍为 0。

## ChoiceChips：原始 DOM 属性存在性与受限比较策略

任务 `6d2eb1d3cc034c88b1b4167728334c8c` 的接受产物为第 2 轮（SHA-256 `6b4bd4b84d866d93e37a0fdbb742ea3d6ea2ce52d39a22088a1c4a43121bce29`）。原静态语义／编译运行／视觉通过，SSM／San AST 100%，原始 DOM 83.33%，原任务 `failed / repair_budget_exhausted`，模型开始 3 次、已知 Tokens 36725。两处差异仅是未选中按钮的 Vue `class=""` 与 San 无 class；它们在 CSS `[class]` 或 DOM 属性读取下可能可观察，不能无条件称为完全等价。

新增 `browser/empty-class-policy.mjs` 做双端保守 AST／模板／CSS 审查，阻断 DOM 访问／反射、未知调用、外部／运行时扩展、CSS 属性选择器／转义／`attr()` 等不明依赖；未知语法保持严格比较。对获准的自包含数据组件，仅在比较副本中归一化精确空 class，原始 DOM 树、原始 TED 和差异完整保留，其他属性与非空 class 不忽略。新报告明确 `empty_class_presence_v1` 策略、原因、改变路径和 `raw_dom_ted`；这是一项版本化、受限观察范围内的比较策略，不是证明任意外部 DOM 观察者等价，也不是原始 DOM 自动变为 100%。

补齐 `rendered_dom_mismatch` 及动作失败诊断，提供实际节点路径／属性差异／策略原因，随现有修复消息传递；未修改生成／修复 Prompt 模板，但实际消息会含新增诊断。候选评分补入 DOM 严格改善，其余原通过维度／新错误保护不变。原始源码和产物、阈值、UI 公式和修复预算未变。

旧验证器直接调用与新适配层均通过；旧 `VisualEvalStage` 通过、DOM／文本均 100%。本次新浏览器重评保留原始 DOM 83.33%，有效比较 DOM 100%，静态语义／编译运行／源基准／结构／视觉全部通过。另用动作文件 `configs/diagnostics/choice-chips-actions.json` 验证即时、每日、关闭、恢复每日四次选择，均通过；每步原始／有效 DOM 差异保留，不回填历史 `not_run`。辅助源模板 AST 87.5% 的差异是 Vue `:key`／San trackby 表达位置，不是本轮失败来源；未把辅助指标改为 100%。

证据见 [ChoiceChips 重评报告](../data/experiments/evaluator_calibration/2026-11-16_modular_choice_chips_dom_replay_v1/REPORT.md)：原报告 SHA-256 `bb45e4d3745e03fdfaf8acc5d4e31a7b79c53fc6bcc07bc6055abe717322994a` 保持不变，核对 46 条历史引用（含重复引用），新证据单独保存并校验清单。本轮实际新增模型调用 0，未上传 LangSmith、未恢复或改绑旧任务；原 36725 Tokens 成本不抹除。

验证：策略／比较纯测试 **10 项通过，25.051 秒**；随后 `python -m unittest discover -s migration_system/tests -p 'test_modular*.py' -v` **53 项通过，167.236 秒**，覆盖真实浏览器正例、CSS `[class]` 保持失败的反例、反射／未知调用拒绝、旧快照不自动改写、非空 class／其他属性不放行、原图路由与回退保护。之后只新增测试（未改生产实现），单独运行 `EmptyClassRepairFeedbackTests` **1 项通过，1.537 秒**：用明确测试客户端验证实际 DOM 诊断和节点属性到达现有修复模型消息，云调用仍为 0。没有声称以同一命令一次跑过全部 54 项，专项不与历史统计叠加当迁移成功样本。原报告与新 7 文件清单、当前实现指纹、Notebook JSON／单元 ID 均核验。
