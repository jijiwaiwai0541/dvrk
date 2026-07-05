# KUKA KR10-R1100-2 动力学参数辨识复现说明

本文档面向第一次接触本项目的同学，用于复现 KUKA KR10-R1100-2 机器人的刚体动力学参数辨识、验证和扭矩预测对比。项目来源于 WPI-AIM 的 `dvrk_dynamics_identification`，当前版本在原始 dVRK 动力学辨识框架上增加了 KUKA KR10-R1100-2 的模型、外部 CSV 数据读取、参数辨识和结果绘图流程。

> 注意：本目录里还保留了原仓库的 MTM/PSM 示例 notebook、测试脚本、缓存文件等。复现 KUKA 参数辨识时主要看本文档列出的文件即可。

## 0. 先配置 dvrk-py27 Conda 环境

本目录保存当前项目实际使用的 `dvrk-py27` Conda 虚拟环境信息。该环境用于运行 KUKA KR10-R1100-2 动力学模型加载、刚体动力学参数辨识、验证和绘图流程。

### 0.1 当前环境摘要

- 环境名：`dvrk-py27`
- Conda 环境路径：`C:\Users\10034\anaconda3\envs\dvrk-py27`
- Python：`2.7.18 |Anaconda, Inc.|`
- 平台：`Windows-10-10.0.26100`
- 解释器：`C:\Users\10034\anaconda3\envs\dvrk-py27\python.exe`

关键软件包版本：

```text
numpy        1.16.6
scipy        1.2.1
sympy        1.5.1
pandas       0.24.2
matplotlib   2.2.3
cloudpickle  1.2.2
pip          19.3.1
pyopt        0.84
```

### 0.2 已打包的环境文件说明

- `environment.full.yml`：完整 Conda 环境导出，包含 `prefix` 字段，记录本机环境路径。
- `environment.portable.yml`：推荐给他人复建环境使用，内容来自完整导出，但去掉了本机 `prefix` 字段。
- `environment.from-history.yml`：只包含用户显式安装过的主要包，较简洁，但复现精度不如 full/portable。
- `conda-explicit-spec.txt`：最精确的 Conda 显式规格，包含具体平台包 URL 和 md5，适合在同平台 Windows 64-bit 上最大程度复现。
- `conda-list.txt`：`conda list -n dvrk-py27` 的文本输出。
- `conda-list.json`：`conda list -n dvrk-py27 --json` 的机器可读输出。
- `pip-freeze.txt`：`python -m pip freeze` 输出，记录 pip 侧看到的包版本。
- `python-platform.txt`：Python 解释器、版本和系统平台信息。
- `SHA256SUMS.txt`：关键环境文件的 SHA256 校验值。

### 0.3 推荐复建方法

如果对方电脑联网，且 Conda 可用，优先使用：

```powershell
cd "项目根目录"
conda env create -f "env_repro/dvrk-py27/environment.portable.yml"
conda activate dvrk-py27
python --version
python -c "import numpy, scipy, sympy, pandas, matplotlib, cloudpickle; print('basic imports ok')"
```

如果环境名已存在，可改名安装：

```powershell
conda env create -n dvrk-py27-repro -f "env_repro/dvrk-py27/environment.portable.yml"
conda activate dvrk-py27-repro
```

### 0.4 精确复建方法

在 Windows 64-bit 平台上，如果需要尽量复现当前机器的二进制包版本，可用显式 spec：

```powershell
conda create -n dvrk-py27-repro --file "env_repro/dvrk-py27/conda-explicit-spec.txt"
conda activate dvrk-py27-repro
python -m pip install pyopt==0.84
```

说明：

- `conda-explicit-spec.txt` 只覆盖 Conda 包。
- `pyopt==0.84` 是 pip 包，在 `pip-freeze.txt` 和 `environment.full.yml` 的 `pip:` 段中记录。
- 如果 `pyopt` 安装失败，但只运行 KUKA CSV 参数辨识和力矩绘图，通常不影响主流程；它主要服务于原始项目中的轨迹优化/pyOpt 路径。

### 0.5 快速验证环境

激活环境后运行：

```powershell
python --version
python -c "import numpy, scipy, sympy, pandas, matplotlib, cloudpickle; print('basic imports ok')"
python view_kuka_pkl.py
```

预期 Python 版本：

```text
Python 2.7.18 :: Anaconda, Inc.
```

如果 `python view_kuka_pkl.py` 能正常读取 `data/kuka_kr10_r1100_2/model/kuka_kr10_r1100_2.pkl`，说明模型反序列化和主要依赖基本可用。

### 0.6 关于 conda-pack

本次尝试使用 `conda-pack` 直接打包完整环境时，环境中存在少量 Conda 管理文件被 pip 覆盖或删除的情况，例如 `backports_abc` 的 metadata 文件不一致。加 `--ignore-missing-files` 后打包过程仍耗时很长并在当前运行时限内未完成，因此没有放入完整环境 zip。

这不代表环境不可用；当前环境可以正常导出包列表，并且 Python 2.7、NumPy、SciPy、SymPy、pandas、Matplotlib、cloudpickle、pyOpt 等版本已记录在本目录文件中。复现时建议优先使用 `environment.portable.yml` 或 `conda-explicit-spec.txt` 重建。

### 0.7 建议复现顺序

项目根目录 `README.md` 说明实验流程；本文件只说明环境复现。建议复现顺序：

1. 按本文件创建并激活 `dvrk-py27` 环境。
2. 回到项目根目录。
3. 按根目录 `README.md` 的第 7-11 节运行模型检查、训练辨识、验证和绘图。

### 0.8 环境文件位置

环境文件已经随项目一起放在：

```text
env_repro/dvrk-py27/
```

同时也提供了一个轻量压缩包，便于单独转发：

```text
env_repro/dvrk-py27-env-files.zip
```

复现时优先看本 README 的本节内容；如果需要机器可读的版本列表，再打开上述目录中的 `environment.portable.yml`、`conda-explicit-spec.txt`、`conda-list.txt` 和 `pip-freeze.txt`。

## 1. 项目目标

本项目要完成的是：给定 KUKA KR10-R1100-2 的关节轨迹数据，包括关节角、角速度、角加速度和关节力矩，通过符号动力学模型生成回归矩阵，然后用最小二乘方法识别机器人动力学基参数，最后用识别出的参数预测关节力矩，并和实测力矩对比。

核心公式可以理解为：

```text
tau = W(q, dq, ddq) * x
```

其中：

- `tau` 是 6 个关节的实测力矩。
- `q, dq, ddq` 是关节角、角速度、角加速度。
- `W` 是由符号动力学模型生成的回归矩阵。
- `x` 是要辨识的动力学基参数向量。

本项目默认使用 ordinary least squares, 即普通最小二乘：

```text
x = argmin ||W x - tau||_2
```

## 2. 目录结构

和 KUKA 复现最相关的文件如下：

```text
.
├── main_kuka_kr10_r1100_2.py
├── run_kuka_ident_with_external_csv.py
├── plot_tau_compare.py
├── view_kuka_pkl.py
├── robot_def.py
├── utils.py
├── data/
│   ├── robot_model_data.py
│   └── kuka_kr10_r1100_2/
│       ├── model/
│       │   └── kuka_kr10_r1100_2.pkl
│       └── optimal_trajectory/
├── dynamics/
├── kinematics/
├── identification/
├── trajectory_optimization/
├── kr10dataset_output_torque/
│   └── 250hz轨迹/
│       ├── 轨迹1/
│       ├── 轨迹2/
│       ├── ...
│       └── 轨迹15/
└── identification_results/
    ├── train_traj1_10_tau_filt5/
    ├── valid_traj11_12_13_15_tau_filt5/
    └── tau_filt5/
```

各文件作用：

- `main_kuka_kr10_r1100_2.py`：定义 KUKA KR10-R1100-2 的 modified DH 参数、摩擦项和电机侧等效惯量项，并生成模型 pickle。
- `data/kuka_kr10_r1100_2/model/kuka_kr10_r1100_2.pkl`：已经生成好的 KUKA 符号动力学模型。复现辨识时可以直接使用，不一定要重新生成。
- `run_kuka_ident_with_external_csv.py`：最重要的脚本。读取轨迹 CSV，滤波，生成回归矩阵，做参数辨识或验证。
- `plot_tau_compare.py`：读取 `*_tau_meas.csv` 和 `*_tau_pred.csv`，画实测力矩、预测力矩和误差。
- `view_kuka_pkl.py`：辅助查看模型 pickle 内容。
- `robot_def.py`：机器人连杆、惯量、摩擦、弹簧、关节变量等符号定义。
- `dynamics/`：符号动力学、回归矩阵、基参数提取。
- `kinematics/`：几何和运动学建模。
- `identification/data_processing.py`：滤波、差分、回归矩阵拼接等数据处理。
- `kr10dataset_output_torque/250hz轨迹/`：原始 KUKA 轨迹数据，每个 `轨迹*/NextGenDrive_dynamics_rad.csv` 是一条轨迹。
- `identification_results/`：已有的辨识和验证结果，可用于对照复现是否成功。

## 3. 可以先忽略的内容

以下内容来自原始 dVRK 项目或开发缓存，复现 KUKA 参数辨识时暂时不用管：

- `main_mtm*.ipynb`
- `main_psm*.ipynb`
- `data/mtm*/`
- `data/psm*/`
- `.idea/`
- `.vscode/`
- `.ipynb_checkpoints/`
- `__pycache__/`
- `*.pyc`
- `test/`

## 4. 环境准备

### 4.1 推荐运行方式

建议在 Windows PowerShell 或 Anaconda Prompt 中运行。因为项目路径里有空格和中文，命令中路径尽量加英文双引号。

进入项目目录：

```powershell
cd "C:\Users\10034\symoro-robots\kuka-kr10-r1100_2\dvrk_dynamics_identification - 副本"
```

### 4.2 Python 版本说明

原始 `dvrk_dynamics_identification` 项目是 Python 2.7 时代的代码。当前 KUKA 入口脚本做了一些兼容处理，部分流程可以在 Python 3 下运行，但最稳妥的方式是使用能够加载现有 pickle 和旧式包结构的环境。

如果机器上已经有可用的 Anaconda 环境，可以先检查：

```powershell
python --version
python -c "import numpy, scipy, sympy, pandas, matplotlib, cloudpickle; print('basic imports ok')"
```

需要的主要包：

```text
numpy
scipy
sympy
pandas
matplotlib
cloudpickle
cvxpy
osqp
pyOpt
```

对 KUKA CSV 辨识主流程来说，最常用的是：

```text
numpy, scipy, sympy, pandas, matplotlib, cloudpickle
```

`cvxpy/osqp/pyOpt` 主要用于原始项目里的凸优化和轨迹优化路径，不跑这些内容时可以先不处理。

### 4.3 如果要新建环境

如果用 Python 3 复现 CSV 辨识，可先尝试：

```powershell
conda create -n kuka-ident python=3.9 numpy scipy sympy pandas matplotlib cloudpickle -y
conda activate kuka-ident
```

如果 Python 3 加载模型 pickle 报错，再改用已有的 Python 2.7/旧 Anaconda 环境。项目脚本中已经对 Python 2 pickle 做了 `latin1` 兼容加载，但不同机器上的 `cloudpickle` 和模块路径仍可能影响反序列化。

## 5. 数据格式

本项目的 KUKA 轨迹 CSV 位于：

```text
kr10dataset_output_torque/250hz轨迹/轨迹*/NextGenDrive_dynamics_rad.csv
```

当前数据采样频率为 250 Hz。CSV 是分号分隔，第一行是列名，例如：

```text
Zeit[sec];
Istposition_1[rad] ... Istposition_6[rad];
Velocity_1[rad/s] ... Velocity_6[rad/s];
Acceleration_1[rad/s^2] ... Acceleration_6[rad/s^2];
Istmoment_1[Nm] ... Istmoment_6[Nm]
```

脚本 `run_kuka_ident_with_external_csv.py` 支持两类输入：

1. 带列名的 CSV：
   - `q1..q6`, `dq1..dq6`, `ddq1..ddq6`, `tau1..tau6`
   - 或 KUKA 风格的 `Istposition_*`, `Velocity_*`, `Acceleration_*`, `Istmoment_*`
   - 或 `AxisPos_Act*`, `AxisVel_Act*`, `AxisAcc_Act*`, `GearTorq_Act*`
2. 无列名的 CSV：
   - 按 `[q1..qN, dq1..dqN, tau1..tauN]` 排列，总列数必须是 `3N`

如果列名包含 `deg` 或 `AxisPos_Act*`，脚本会自动把角度转为弧度。本项目当前 CSV 已经是 `rad/rad/s/rad/s^2/Nm`，无需额外单位转换。

## 6. 复现总流程

推荐按下面顺序跑：

1. 检查目录和环境。
2. 直接使用已有模型 pickle 做一次参数辨识。
3. 用训练集 `轨迹1-10` 识别参数。
4. 用验证集 `轨迹11,12,13,15` 验证参数。
5. 画训练集和验证集的力矩对比图。
6. 和 `identification_results/` 中已有结果对比。

## 7. 第一步：检查模型 pickle

项目中已经包含模型：

```text
data/kuka_kr10_r1100_2/model/kuka_kr10_r1100_2.pkl
```

可以先运行：

```powershell
python view_kuka_pkl.py
```

如果该脚本正常输出模型信息，说明当前 Python 环境基本能加载模型。

如果报 `ModuleNotFoundError`、`ImportError` 或 pickle 相关错误，请确认当前目录就是项目根目录，并优先在项目根目录运行命令。

## 8. 第二步：重新生成 KUKA 符号动力学模型

通常不需要重新生成，因为 `data/kuka_kr10_r1100_2/model/kuka_kr10_r1100_2.pkl` 已经存在。只有在修改 DH 参数、摩擦项、电机惯量项或符号模型代码后，才需要重新生成。

重新生成命令：

```powershell
python main_kuka_kr10_r1100_2.py
```

输出文件：

```text
data/kuka_kr10_r1100_2/model/kuka_kr10_r1100_2.pkl
```

`main_kuka_kr10_r1100_2.py` 中的关键设置：

- 使用 modified DH。
- 6 个转动关节。
- 启用连杆惯量参数。
- 启用电机侧等效惯量参数 `Ia_i * ddq_i`。
- 启用每个关节的库仑摩擦和粘性摩擦。
- 摩擦类型为 `['Coulomb', 'viscous']`。

如果重新生成模型很慢，这是正常的，因为 SymPy 符号动力学和基参数提取计算量较大。

## 9. 第三步：训练集参数辨识

本文档推荐复现现有结果中的训练集：

```text
训练轨迹：轨迹1, 轨迹2, ..., 轨迹10
采样频率：250 Hz
滤波截止频率：5 Hz
裁剪：每条轨迹滤波后首尾各去掉 200 个样本
输出目录：identification_results/train_traj1_10_tau_filt5/
输出前缀：train_traj1_10_tau_filt5
```

在 PowerShell 中运行：

```powershell
python run_kuka_ident_with_external_csv.py `
  --model-pkl "data/kuka_kr10_r1100_2/model/kuka_kr10_r1100_2.pkl" `
  --csv `
    "kr10dataset_output_torque/250hz轨迹/轨迹1/NextGenDrive_dynamics_rad.csv" `
    "kr10dataset_output_torque/250hz轨迹/轨迹2/NextGenDrive_dynamics_rad.csv" `
    "kr10dataset_output_torque/250hz轨迹/轨迹3/NextGenDrive_dynamics_rad.csv" `
    "kr10dataset_output_torque/250hz轨迹/轨迹4/NextGenDrive_dynamics_rad.csv" `
    "kr10dataset_output_torque/250hz轨迹/轨迹5/NextGenDrive_dynamics_rad.csv" `
    "kr10dataset_output_torque/250hz轨迹/轨迹6/NextGenDrive_dynamics_rad.csv" `
    "kr10dataset_output_torque/250hz轨迹/轨迹7/NextGenDrive_dynamics_rad.csv" `
    "kr10dataset_output_torque/250hz轨迹/轨迹8/NextGenDrive_dynamics_rad.csv" `
    "kr10dataset_output_torque/250hz轨迹/轨迹9/NextGenDrive_dynamics_rad.csv" `
    "kr10dataset_output_torque/250hz轨迹/轨迹10/NextGenDrive_dynamics_rad.csv" `
  --fs 250 `
  --fc-q 5 `
  --fc-dq 5 `
  --fc-ddq 5 `
  --fc-tau 5 `
  --cut-num 200 `
  --out-dir "identification_results/train_traj1_10_tau_filt5" `
  --save-prefix "train_traj1_10_tau_filt5"
```

运行成功后，输出目录中应有：

```text
train_traj1_10_tau_filt5_x_ols.csv
train_traj1_10_tau_filt5_rmse.csv
train_traj1_10_tau_filt5_nrmse.csv
train_traj1_10_tau_filt5_tau_meas.csv
train_traj1_10_tau_filt5_tau_pred.csv
```

这些文件含义：

- `*_x_ols.csv`：最小二乘识别出的动力学基参数向量。
- `*_rmse.csv`：每个关节的力矩 RMSE，单位 N m。
- `*_nrmse.csv`：每个关节的归一化 RMSE。
- `*_tau_meas.csv`：滤波和裁剪后的实测关节力矩。
- `*_tau_pred.csv`：模型预测关节力矩。


## 10. 第四步：验证集预测

验证集不重新识别参数，而是读取训练得到的 `x_ols`，只做力矩预测和误差统计。

本文档推荐复现现有验证结果：

```text
验证轨迹：轨迹11, 轨迹12, 轨迹13, 轨迹15
参数文件：identification_results/train_traj1_10_tau_filt5/train_traj1_10_tau_filt5_x_ols.csv
输出目录：identification_results/valid_traj11_12_13_15_tau_filt5/
输出前缀：valid_traj11_12_13_15_tau_filt5
```

运行：

```powershell
python run_kuka_ident_with_external_csv.py `
  --model-pkl "data/kuka_kr10_r1100_2/model/kuka_kr10_r1100_2.pkl" `
  --csv `
    "kr10dataset_output_torque/250hz轨迹/轨迹11/NextGenDrive_dynamics_rad.csv" `
    "kr10dataset_output_torque/250hz轨迹/轨迹12/NextGenDrive_dynamics_rad.csv" `
    "kr10dataset_output_torque/250hz轨迹/轨迹13/NextGenDrive_dynamics_rad.csv" `
    "kr10dataset_output_torque/250hz轨迹/轨迹15/NextGenDrive_dynamics_rad.csv" `
  --fs 250 `
  --fc-q 5 `
  --fc-dq 5 `
  --fc-ddq 5 `
  --fc-tau 5 `
  --cut-num 200 `
  --x-param "identification_results/train_traj1_10_tau_filt5/train_traj1_10_tau_filt5_x_ols.csv" `
  --out-dir "identification_results/valid_traj11_12_13_15_tau_filt5" `
  --save-prefix "valid_traj11_12_13_15_tau_filt5"
```

运行成功后应有：

```text
valid_traj11_12_13_15_tau_filt5_x_used.csv
valid_traj11_12_13_15_tau_filt5_rmse.csv
valid_traj11_12_13_15_tau_filt5_nrmse.csv
valid_traj11_12_13_15_tau_filt5_tau_meas.csv
valid_traj11_12_13_15_tau_filt5_tau_pred.csv
```

## 11. 第五步：画力矩对比图

### 11.1 训练集图

训练集每条轨迹经过 `--cut-num 200` 后的样本数如下：

```text
轨迹1 : 3335
轨迹2 : 3642
轨迹3 : 3822
轨迹4 : 3447
轨迹5 : 3149
轨迹6 : 3466
轨迹7 : 3363
轨迹8 : 3140
轨迹9 : 3735
轨迹10: 3549
```

画训练集对比图：

```powershell
python plot_tau_compare.py `
  --prefix "identification_results/train_traj1_10_tau_filt5/train_traj1_10_tau_filt5" `
  --fs 250 `
  --segments "traj1:3335,traj2:3642,traj3:3822,traj4:3447,traj5:3149,traj6:3466,traj7:3363,traj8:3140,traj9:3735,traj10:3549" `
  --save "identification_results/train_traj1_10_tau_filt5/train_traj1_10_tau_filt5_compare_sci.png"
```

### 11.2 验证集图

验证集每条轨迹经过 `--cut-num 200` 后的样本数如下：

```text
轨迹11: 3356
轨迹12: 3987
轨迹13: 3081
轨迹15: 3400
```

画验证集对比图：

```powershell
python plot_tau_compare.py `
  --prefix "identification_results/valid_traj11_12_13_15_tau_filt5/valid_traj11_12_13_15_tau_filt5" `
  --fs 250 `
  --segments "traj11:3356,traj12:3987,traj13:3081,traj15:3400" `
  --save "identification_results/valid_traj11_12_13_15_tau_filt5/valid_traj11_12_13_15_tau_filt5_segmented_sci.png"
```


## 12. 导出带符号标签的参数表

如果需要把 `x_ols` 中每个数对应到符号动力学基参数，可以使用：

```powershell
python export_identified_params.py `
  --model-pkl "data/kuka_kr10_r1100_2/model/kuka_kr10_r1100_2.pkl" `
  --x-param "identification_results/train_traj1_10_tau_filt5/train_traj1_10_tau_filt5_x_ols.csv" `
  --out "identification_results/train_traj1_10_tau_filt5/train_traj1_10_tau_filt5_x_ols_labeled.csv"
```

输出文件列为：

```text
index, base_parameter, identified_value
```

## 13. 参数和选项解释

`run_kuka_ident_with_external_csv.py` 常用参数：

- `--model-pkl`：机器人模型 pickle 路径。
- `--csv`：一个或多个轨迹 CSV 路径，适合明确指定训练/验证轨迹。
- `--csv-dir`：轨迹根目录。
- `--csv-pattern`：配合 `--csv-dir` 使用的 glob 模式。
- `--fs`：采样频率。当前数据为 `250` Hz。
- `--param-space base`：使用基参数空间，默认值，推荐。
- `--param-space bary`：使用完整 barycentric 参数空间，一般不用于当前复现。
- `--fc-q`：关节角低通滤波截止频率，单位 Hz。
- `--fc-dq`：关节角速度低通滤波截止频率，单位 Hz。
- `--fc-ddq`：关节角加速度低通滤波截止频率，单位 Hz。
- `--fc-tau`：关节力矩低通滤波截止频率，单位 Hz。
- `--filter-order`：Butterworth 滤波器阶数，默认 `6`。
- `--cut-num`：滤波后每条数据首尾裁剪的样本数，当前复现用 `200`。
- `--use-csv-ddq`：使用 CSV 中已有的角加速度列。默认不加时，脚本会由速度差分并滤波得到加速度。
- `--x-param`：已有参数向量。加上该参数时进入验证模式，不重新做最小二乘。
- `--out-dir`：输出目录。
- `--save-prefix`：输出文件前缀。

`plot_tau_compare.py` 常用参数：

- `--prefix`：结果文件前缀，不带 `_tau_meas.csv` 后缀。
- `--fs`：采样频率。
- `--start`：起始绘图时间，单位秒。
- `--duration`：绘图时长，单位秒；为 `0` 时画全部。
- `--segments`：分段标签和样本数，用于在图中区分不同轨迹。
- `--save`：保存图像路径。
- `--despike-error`：仅显示时对残差去孤立尖峰。
- `--smooth-error`：仅显示时对残差做滚动中值平滑。
- `--error-ylim-match-torque`：残差图使用对应力矩图的纵轴范围。

## 14. 如何确认复现成功

完成复现后，建议检查：

1. 训练结果是否生成 `train_traj1_10_tau_filt5_x_ols.csv`。
2. 验证结果是否生成 `valid_traj11_12_13_15_tau_filt5_x_used.csv`。


5. 图像中预测力矩总体能跟随实测力矩趋势。
6. 如果误差略有差别，先检查 Python/NumPy/SciPy 版本、是否使用了 `--use-csv-ddq`、滤波截止频率和 `--cut-num` 是否一致。

## 15. 常见问题

### 15.1 路径里有空格或中文导致命令失败

用英文双引号包住路径。例如：

```powershell
cd "C:\Users\10034\symoro-robots\kuka-kr10-r1100_2\dvrk_dynamics_identification - 副本"
```

### 15.2 CSV 读取失败

当前 CSV 是分号分隔，脚本使用 `pandas.read_csv(..., sep=None, engine="python")` 自动推断分隔符。若仍失败，检查 CSV 第一行列名是否存在，或是否被 Excel 另存为了异常编码。

### 15.3 提示找不到 `data_processing`

必须从项目根目录运行脚本。不要在 `identification/` 或其他子目录里运行。

正确：

```powershell
cd "C:\Users\10034\symoro-robots\kuka-kr10-r1100_2\dvrk_dynamics_identification - 副本"
python run_kuka_ident_with_external_csv.py ...
```

### 15.4 pickle 加载失败

先确认模型文件存在：

```powershell
dir "data/kuka_kr10_r1100_2/model/kuka_kr10_r1100_2.pkl"
```

再确认依赖：

```powershell
python -c "import cloudpickle, sympy, numpy; print('ok')"
```

如果 Python 3 加载失败，换 Python 2.7 或原来生成该 pickle 的环境。

### 15.5 重新生成模型很慢

正常。符号动力学和基参数 QR 分解计算比较耗时。只复现实验结果时，可以直接用已有的 `kuka_kr10_r1100_2.pkl`。

### 15.6 误差和参考结果不一致

优先检查以下项目：

- 训练轨迹是否为 `轨迹1-10`。
- 验证轨迹是否为 `轨迹11,12,13,15`。
- `--fs` 是否为 `250`。
- 四个滤波截止频率是否都是 `5`。
- `--cut-num` 是否为 `200`。
- 是否误加了 `--use-csv-ddq`。
- 是否覆盖了旧结果但读错了 `--x-param`。

## 16. 给复现者的最短命令清单

如果只想快速跑通，按顺序执行：

```powershell
cd "C:\Users\10034\symoro-robots\kuka-kr10-r1100_2\dvrk_dynamics_identification - 副本"
python view_kuka_pkl.py
```

然后执行第 9 节训练命令、第 10 节验证命令、第 11 节画图命令。

## 17. 原始项目引用

本项目基于：

Yan Wang, Radian Gondokaryono, Ali Munawar, and Gregory S. Fischer,
"A Convex Optimization-Based Dynamic Model Identification Package for the da Vinci Research Kit",
IEEE Robotics and Automation Letters, 2019.

原始仓库：

```text
https://github.com/WPI-AIM/dvrk_dynamics_identification
```

