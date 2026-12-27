# Receipt Splitter

Splits a receipt between people in integer kyat: subtotal from
`price * qty`, an optional service-charge percent, and per-person shares
that always add back up to the total exactly (the remainder goes
1 kyat at a time to the first people — never lost, never invented).
No floats anywhere, so the numbers a shop prints are the numbers you get.

## Run / test (from this directory)

```sh
zepa check .
zepa test .
zepa run main.zp
ZEPA_PEOPLE=4 ZEPA_SERVICE_PCT=5 zepa run main.zp
```

Default run: subtotal 10200 kyat, 10% service = 1020, total 11220 for
3 people, 3740 each.

## Honest limitations

- Equal split only; no per-person item assignment.
- Service percent is a whole number 0–100; the service amount itself is
  integer-divided (`subtotal * pct / 100`), matching how kyat is paid.

---

# Receipt Splitter (မြန်မာ)

ဘေလ်ကို လူအရေအတွက်အလိုက် ကျပ်ငွေအပြည့်ကိန်းဖြင့်သာ ခွဲပေးပါသည်။
ဝန်ဆောင်ခ ရာခိုင်နှုန်း ထည့်နိုင်ပြီး တစ်ဦးချင်းစီ ပေးရမည့်ပမာဏများ
ပေါင်းလိုက်လျှင် စုစုပေါင်းနှင့် အတိအကျ ကိုက်ညီပါသည် (အကြွင်းကို
ပထမလူများထံ ၁ ကျပ်စီ ထည့်ပေးသည်)။

```sh
zepa check .
zepa test .
zepa run main.zp
ZEPA_PEOPLE=4 ZEPA_SERVICE_PCT=5 zepa run main.zp
```
