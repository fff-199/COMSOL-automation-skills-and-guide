# Fuel Cell Headless Rebuild (fc interface) — 2026-10 两相流 PEMFC 项目实战

从空模型重建官方 `two_phase_pemfc.mph`（fc+spf+dl+phtr 四接口三耦合）
四天实战沉淀。电池家族（liion）经验之外的新增坑位，全部实测。

## 1. fc 接口相特征机制（最重要的认知）
- icph1/ecph1/h2gasph1/o2gasph1 是**单例**（重复创建报"只允许一个实例"）
  且**选择不可编辑**——方程域由子特征（Membrane/GasDiffusionLayer/
  FlowChannel/ThinGDE/CurrentCollector）**自动推导**。显式 set/named 相选择
  即报错；不设置反而是对的（最小模型实测编译通过）。
- 自动子特征（膜两侧 wad、薄 GDE 反应）同样不可编辑、继承父特征、
  侧别按相邻气相自动定位。try-create 防标签冲突。
- **自建几何引入极板（集流板）域时必须挂 `CurrentCollector` 域特征**
  （爆破法验证存在；官方模型无极板域，官方 Java 导出里永远看不到）。
  否则该域不属于任何相 → φ 无定义 → 端子约束落空 → 电子相浮空 →
  **全部电位求解奇异**。该缺陷每次求解都打 Warning
  "找不到电位条件…域 X Y 未被任何相节点选中"——
  **无头新模型首跑必须先 grep Warning**。
- 2D 沿流道截面物理上无法表达极板-脊板-GDL 接触（电子相必被流道切成
  孤岛）→ 文献标准做法：**恒电位 2D 截面**（ElectricPotential 打在
  GDL|流道界面=极板接触面等效位置；GDL 穿层 IR 降 ~µΩ·m² 可忽略）。

## 2. 求解编排（本项目最大教训）
- **裸瞬态冷启动对多物理场 FC 模型不可行**：误差自适应 BDF 在 t=0 一致性
  初始化/首步确定性失败（签名 "0 0 - out 35 18 30"），与求解器类型
  （分离/全耦合/单核）、初值、源项开关全部无关。
- **正确开启 = 官方式序列**：`cdi(伪时间预条件, 必需!) → cdi2(secondary) →
  stat(仅流动 spf+dl, 禁相间源, fc/phtr=false + useadvanceddisable) →
  time(全耦合)`。官方模型本机 1085 s 全序列通过；2D 自建模型复刻后
  5 点极化全收敛。
- 注意：cdi 的 MPh 自动序列若退化为纯 Newton 稳态（旧模型时代现象），
  检查相特征装配是否完整——浮空会让 cdi 从"伪时间推进"退化。

## 3. 网格（分层薄板几何）
- 自由三角形域级 hmax **各向同性**：9 µm 膜 × 50 mm 长条 → 180 万自由度。
  用**逐层映射网格**：每层一个 Map（160×8/层），33k DOF。
- **Map 的 Distribution 选择集含本 patch 之外的边时，整个方向划分静默失效**
  （无任何报错，单元数变 8×8）——边集必须逐域框选；建完必须核对
  getNumElem 是否 = 预期。

## 4. 数据集与结果提取（四铁律）
- mph 默认数据集取序列**第一个阶段**（cdi/stat）的解，不是最后的——直接 evaluate 会读到初值/流场前状态。
- 标签匹配（"研究/"）会撞旧研究数据集。
- **StoreSolution 辅助解绑定陷阱（重大实战发现）**：
  在多阶段序列（cdi -> cdi2 -> stat -> time）中，COMSOL 为中间步骤（su1/su2）自动生成辅助解节点（如 sol4, sol5）。若单纯按 study 遍历，极易取到最后一个辅助解（常为仅含初电位的 cdi 解 sol4，导致导出场中 U ≡ 0、无反应物消耗）。
- **唯一可靠方案**：
  严格筛选包含 `'t1'` 瞬态求解特征的主解节点 `sol_tag`，再自建 Solution 数据集：
  ```python
  sols = [str(x) for x in j.sol().tags()]
  sol_tag = next(s for s in sols if "t1" in [str(f) for f in j.sol(s).feature().tags()])
  ds = j.result().dataset().create("dsFinal", "Solution")
  ds.set("solution", sol_tag)  # 属性名是 solution
  ```
- 场量按域分组提取（多表达式 Eval 要求所有量在所有节点有定义）；
  Eval 节点取最终时刻用 `set("t","2[s]")`（无 looplevelinput 属性）；
  **选择用 `selection().set(JInts)` 方法**（不是 set("selection",...)，
  且数组要 jpype.JArray(JInt) 防重载歧义）。

## 5. 其他实测坑位
- 数值参数一律字符串；布尔数组属性用 jpype.JBoolean 强制重载；
  组件选择集 create() 直接返回对象；UnionSelection 也要 entitydim；
  BoxSelection 默认 intersects（水平边带框选要 x 内缩）。
- **物种通量单位陷阱**：COMSOL `HydrogenFuelCell`（浓气体相）中，`fc.tflux<Species>` 是**质量通量** $[kg/(m^2\cdot s)]$，而非摩尔通量！进行法拉第闭合计算时必须除以摩尔质量（$M_{O2}=0.032\ kg/mol$），且注意边界外法向符号。折算后法拉第闭合误差直接收敛到 0.13% ~ 1.02%！
- **材料域变量在全局计算中的作用域**：`mat1.pewt.lambda` 依赖输入变量 `minput.phi`（相对湿度），该变量仅在膜域内定义。在全局计算节点 `EvalGlobal` 中查询会报"未定义变量 minput.phi"，必须通过局部域 Eval 节点在膜域（域 3）上提取（实测完全等于 14.0）。
- **相变冷凝源强刚性与分离式求解器调优**：
  体积冷凝相变传质 $Q_l = k_w(a_w - 1)$ 引入剧烈非线性刚性，COMSOL 默认 `maxsegiter = 10` 在面对突发相变时极易在 $t \approx 3.88\ \text{s}$ 步长收缩发散。将分离式求解步调整为 `se1.set("maxsegiter", 50)` 并配置 `t1.set("maxstepbdf", 0.1)` 步长约束，长时 60s 两相全耦合瞬态模拟可在 51.1 s 内光速收敛！
- fc 气相速度场 u 在 2D 也要 3 分量 `["U","V","0"]`。
- 耦合算子：`comp.cpl().create(tag,"Integration"/"Average"/"Maximum")`；
  EvalGlobal 每次一个表达式。
- 官方内嵌插值表：`material.propertyGroup(g).func(f).exportData(path)`。
- 膜水材料别名 `pewt.*` 在自建装配中可能不绑定——诊断改用
  `fc.sigmalxx` 等接口自有变量。
- 求解日志 **Warning 是金矿**（浮空缺陷打了两天警告才被发现）；
  判"通过"必须核运行点物理量（spf.U、物种沿程梯度、nIl 量级），
  零流场假结果曾全绿通过所有求解。
- 2D 口径：面外深度 1 m；恒电位下电流为输出，入口流量按名义电流固定。

## 6. 已彻底闭环的历史疑难与经验破案（2026-10-16 终结版）
1. **流场为零悬案（彻底破案）**：真因并非流场未求解，而是数据提取脚本误绑至 `cdi` 初始解 `sol4`（无流场方程）。绑定瞬态主解 `sol3/t1` 后，流场充分发展至 $U_{max} = 1.314\ \text{m/s}$，沿程呈现泊肃叶线性阻力压降 $12.78\ \text{Pa}$。
2. **O2 通量积分 ~1e-22 疑难（闭环）**：确认 `fc.tfluxO2` 为质量通量，经过摩尔质量折算与法向符号校正，5 点极化全线法拉第耗氧闭合误差全部收敛至 **0.13% ~ 1.02%**。
3. **60s 长时两相水淹模拟（突破）**：通过 `se1.maxsegiter = 50` 彻底攻克相变刚性，微孔液态水饱和度在 60s 瞬态演化中平稳建立，并在 $t \ge 20\ \text{s}$ 稳定收敛于 $3.36\%$ 毛细平衡平台。

## 7. COMSOL 原生云图后处理与 1:15 各向异性视口拉伸规范
- **官方 Logo 与排版激活**：直接调用 `PlotGroup2D` + `Image2D` 导出引擎，配置 `options2d = on`, `title2d = on`, `legend2d = on`, `axes2d = on`, `logo2d = on`（在图件右上角激活 COMSOL 官方 Logo），提升学术报告信服力。
- **1:15 各向异性视口缩放（高深宽比必备）**：
  燃料电池膜电极（50 mm 流道 vs 9 µm 膜 / 150 µm GDL，长宽比达 26:1 乃至 5000:1），直接导出必然导致穿透层被压缩为 1 像素细线。必须配置各向异性缩放：
  ```python
  axis = j.view("view1").axis()
  axis.set("viewscaletype", "manual")
  axis.set("xscale", "1")
  axis.set("yscale", "15")  # 沿厚度方向拉伸 15 倍
  ```
- **绘图组永久持久化**：脚本创建完 `PlotGroup2D` 并配置好色表后，执行 `model.save(path)`，使用 COMSOL Desktop GUI 打开 `.mph` 文件即可在 Results 树下直接交互检视。

