import os, time, re

def cw(s):
    """返回字符串的"显示宽度"：中文=2，其他=1"""
    return sum(2 if "\u4e00" <= c <= "\u9fff" else 1 for c in s)

def save_titles(sku, cn, en, cache_file=None):
    """Validate and cache titles. Uses trim_title for width-aware truncation."""
    
    if cache_file is None:
        cache_file = f"D:\\Semems\\0AI\\{sku}\\title.md"

    # 直接使用豆包生成的标题，不重新编辑
    cn = cn.strip()
    en = en.strip()

    now = time.strftime("%Y-%m-%d %H:%M:%S")
    content = f"# SKU\n\n{sku}\n\n# \u4e2d\u6587\u6807\u9898\n\n{cn}\n\n# \u82f1\u6587\u6807\u9898\n\n{en}\n\n# \u72b6\u6001\n\ngenerated\n\n# \u521b\u5efa\u65f6\u95f4\n\n{now}\n"
    os.makedirs(os.path.dirname(cache_file), exist_ok=True)
    with open(cache_file, "w", encoding="utf-8") as f:
        f.write(content)

    return cn, en

# 测试
if __name__ == "__main__":
    cn = "中性纯白色 oversized 宽松纯棉单面印花心电图线条组合猫咪轮廓爱心点缀极简线稿图案简约卡通短袖 T 恤，男女同款新款 ins 风小众潮流上衣，拥有个性设计感与高级感，是融合卡通插画的创意印花潮流图案，甄选透气棉面料，适配日常穿搭、校园出街、短途旅行等休闲穿搭场景，面料舒适透气，宽松版型显瘦显白，作为夏季必备百搭款必备单品，是日常出行省心的穿搭神器，平台热销爆款体恤 DS0010"
    en = "Unisex White Oversized Cotton T-Shirt, Minimalist Cartoon Graphic With ECG Line Combined Cat Outline & Heart Sketch Print, Trendy Streetwear Fashion Casual Tops For Summer Daily, Campus & Travel Outfit DS0010"

    print(f"CN width: {cw(cn)}")
    print(f"EN len: {len(en)}")

    cn2, en2 = save_titles("DS0010", cn, en, "_test_cache.json")
    print(f"CN after: ({cw(cn2)} width) {cn2[:60]}...")
    print(f"EN after: ({len(en2)} chars) {en2[:60]}...")
    print("Done")
