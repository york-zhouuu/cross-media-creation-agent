# drawing-workspace Specification

## Purpose
TBD - created by archiving change add-cross-media-creation-prototype. Update Purpose after archive.
## Requirements
### Requirement: 在同一张画布上试用不同来源的元素

画布 SHALL 支持从参考图取色、添加可摆放的参考图或绘画元素、用预置形状（如圆、方、线）和自由手绘画出简单笔触，并移动、缩放或删除已摆入的元素。声音带来的间距建议 SHALL 可以应用到一组图形，应用后孩子 SHALL 可以重新摆放具体位置。

#### Scenario: 把一张照片和一段音乐用在同一画稿
- **WHEN** 孩子使用照片的蓝紫配色，采用鼓点建议摆出一排路灯，并拖动最后两盏灯
- **THEN** 画布显示选用的颜色和调整后的排列，孩子仍可以打开两种元素的原素材

#### Scenario: 用预置形状和手绘画出元素
- **WHEN** 孩子拖出一个圆形，又随手画了几笔
- **THEN** 两者都成为画布上可移动、缩放、删除的元素

### Requirement: 保存可继续编辑的草稿并导出图像

系统 SHALL 保存作品意图、画布状态以及所采用元素的素材出处，使孩子能在同一浏览器重新打开并编辑草稿。系统 SHALL 支持把当前画面导出为图像。

#### Scenario: 重新打开并继续画
- **WHEN** 孩子保存草稿，关闭画布后重新打开同一项目
- **THEN** 系统恢复当时的元素、位置和素材出处，并允许孩子继续调整

#### Scenario: 带出一张能继续用的图
- **WHEN** 孩子导出当前草稿
- **THEN** 系统提供一张呈现当前画面的图像文件

