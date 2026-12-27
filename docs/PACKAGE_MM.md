# Zepa Package Guide (မြန်မာ)

| လက်ရှိ release line | `v2.13.0` |

English version: [PACKAGE_EN.md](PACKAGE_EN.md) · မူရင်း: [PACKAGE.md](PACKAGE.md)

## Package ဆိုသည်မှာ

Zepa package သည် `zepa.toml` manifest ပါသော directory ဖြစ်ပြီး၊ source module များကို `[package]` နှင့် `[dependencies]` အောက်တွင် စီမံသည်။ Version ကို SemVer (`X.Y.Z`) ဖြင့် သတ်မှတ်ရမည်။

## အဓိက command များ

- `zepa new <name>` — package အသစ် စတင်ရန်
- `zepa add <dependency>` — dependency ထည့်ရန်
- `zepa build` — package ကို build လုပ်ရန်
- `zepa run` — entry point ကို run ရန်
- `zepa test` — test များ run ရန်
- `zepa publish --dry-run` — publish မလုပ်မီ စစ်ဆေးရန်

## မှတ်ချက်

Publish လုပ်မည့် package တိုင်းတွင် manifest၊ README နှင့် version metadata များ ကိုက်ညီရမည်။ အသေးစိတ် စည်းမျဉ်းများကို English version တွင် ကြည့်ပါ။
