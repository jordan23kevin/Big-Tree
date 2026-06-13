with open('E:/Codex/script/店小秘上款2.0/actions/browser_ops.py', 'r', encoding='utf-8') as f:
    content = f.read()

count = 0
positions = []
i = 0
while i < len(content) - 2:
    if content[i] == '"' and content[i+1] == '"' and content[i+2] == '"':
        count += 1
        positions.append(i)
        i += 3
    else:
        i += 1

print(f'Total """ count: {count}')
if count % 2 != 0:
    # 奇数，open比close多1，最后一个open在positions[-2]？不对，positions里每个元素都是一次"""出现，所以：
    # 第0个: open
    # 第1个: close
    # 第2个: open
    # 第3个: close
    # ...
    # 第n个，如果n偶数 → open，n奇数 → close
    # 总count是奇数 → 最后一个是count-1=偶数 → 最后一个是open，没有close
    last_open_pos = positions[-1]
    print(f'Last unclosed open at position: {last_open_pos}')
    start = max(0, last_open_pos - 50)
    end = last_open_pos + 50
    print('Context:')
    print(repr(content[start:end]))
