# Zepa Syntax Guide (မြန်မာ)

| လက်ရှိ release line | `v2.13.0` |

မူရင်း: [SYNTAX_GUIDE.md](SYNTAX_GUIDE.md) · အသုံးပြုနည်း: [USAGE_MM.md](USAGE_MM.md)

## အခြေခံ program

```zepa
fn main():
    say "hello, zepa"
end
```

## Variable နှင့် function

- `let` ဖြင့် variable ကြေညာသည်။
- `fn` ဖြင့် function ကြေညာပြီး `return` ဖြင့် တန်ဖိုး ပြန်ပေးသည်။
- `if` / `else` ဖြင့် အခြေအနေ စစ်ပြီး `for` / `while` ဖြင့် ထပ်ခါထပ်ခါ လုပ်ဆောင်သည်။
- `say` ဖြင့် output ထုတ်ပြီး `raise` ဖြင့် error တင်သည်။

## မှတ်ချက်

Block များကို `end` ဖြင့် ပိတ်ရမည်။ Grammar အပြည့်အစုံနှင့် edge case များကို မူရင်း syntax guide တွင် ကြည့်ပါ။
