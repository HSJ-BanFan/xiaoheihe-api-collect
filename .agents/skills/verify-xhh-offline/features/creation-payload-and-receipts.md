# 投稿载荷与模拟回执

按[技能入口](../SKILL.md)运行既有测试。`cli/xhh_sdk/payload.py` 的 `Post.build()` 在本地构造表单。`cli/xhh_sdk/client.py` 的 `publish()` 会请求远端，即使 `draft=True` 也会保存草稿。这里只在传输已替换的测试中调用客户端。

## 基本复测

在 `cli/` 运行：

```console
python -B -m pytest tests/test_offline.py tests/test_protocol_dispatch.py -p no:cacheprovider --basetemp "<EXTERNAL_TEMP>/pytest-payload" -q
```

检查 `draft` 默认明确为 `1`，正文 blocks 与 hashtags 按 JSON 字符串提交，topic_ids 以逗号分隔，文章 visibility 才生成 view_limit。构造阶段未上传的本地图片引用被拒绝。

模拟回执核对 App 与 Web 响应形状。创建 ID 必须是正整数或对应数字字符串，拒绝布尔值、缺失值和畸形值。合法 ID 规范化为字符串，失败不触发跨协议重试。

## 按需扩展

```console
python -B -m pytest tests/test_creation_payload.py -p no:cacheprovider --basetemp "<EXTERNAL_TEMP>/pytest-creation" -q
```

扩展组核对 `post_plan` 格式与长度、`extra_declaration` 的整数选项、缺省字段省略、非法元数据在上传前拒绝，以及 Web 公开投稿所需社区 ID 的校验。测试替换上传与请求，使用合成正文及模拟回执。

## 证据边界

载荷构造成功、模拟 `link_id` 或本地生成的 URL 不能证明真实草稿、投稿、图片上传、平台读回或公开可见性。不要直接运行发布、上传、删除、评论或消息命令作为离线验证。`--confirm` 是产品写入门禁，不是本任务的线上授权。
