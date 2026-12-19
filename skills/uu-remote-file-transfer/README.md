# uu-remote-file-transfer

在电脑与手机/平板/另一台电脑之间用网易 UU 远程互传文件：判势、唤出界面、驱动“文件传输”面板、剪贴板互传、对端落地核验。

## 适用场景

用户说“用 UU 远程把文件发到手机 / 传到另一台设备 / 从手机拉回录屏”“传到手机上”且本机装了 UU 远程时使用。

## 核心内容

- 硬约束：UU 远程命令行 `uuyc-cli` 没有文件传输命令，不要凭想象用 file/send/upload。
- `scripts/` 提供 uu-status、uu-ui、uu-stage、uu-watch-recv 四个 PowerShell 脚本。

## 怎么用

1. 先读同目录 `SKILL.md`（触发条件与完整规则）。
2. 按其中流程执行；需要脚本时使用本目录 `scripts/` 或 `assets/`。
3. 交付前按 Skill 内写的验收/审计项自检。

## 目录

- `SKILL.md`
- `references/`
  - `labels.md`
- `scripts/`
  - `uu-stage.ps1`
  - `uu-status.ps1`
  - `uu-ui.ps1`
  - `uu-watch-recv.ps1`

## 备注

实测沉淀自 B:\uu-skill-work 等试验。
