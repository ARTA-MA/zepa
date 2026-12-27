# Registry index signing runbook (maintainer)

အခြေအနေ: **ပြင်ဆင်ပြီး၊ မလုပ်ရသေးပါ။** Live registry index
(`https://zepalang-dev.github.io/zepa-packages/index.json`၊ repo
`ZepaLang-Dev/zepa-packages`) သည် checksum-only သာ ဖြစ်သည်:
`index.json.asc` မတင်ရသေး၊ binary ထဲ fingerprint pin မလုပ်ရသေး၊
CLI တွင် OpenPGP verifier မပါသေးသဖြင့် signature ရှိလျှင်ပင်
`unverified` ဟုသာ ပြပြီး `verified` ဟု ဘယ်တော့မှ မဆိုပါ
(`docs/REGISTRY_INDEX_SIGNING_CACHE_MM.md` ကြည့်ပါ)။ ဤ runbook သည်
ထိုကွက်လပ်ကို လုံခြုံသောအစီအစဉ်ဖြင့် ပိတ်ရန် maintainer လုပ်ထုံးဖြစ်သည်။
Key အသစ် ထုတ်ရန်၊ private key ရွှေ့ရန်၊ key holder အတည်မပြုသော
fingerprint တင်ရန် ဤစာတမ်းက ခွင့်မပြုပါ။

## အခြေခံစည်းမျဉ်းများ

- Private signing key သည် repository၊ registry repo ၏ CI secret၊
  chat၊ ဤစာတမ်းထဲသို့ ဘယ်တော့မှ မဝင်ရ။ Sign လုပ်ခြင်းသည် maintainer
  ၏ local လုပ်ဆောင်ချက်ဖြစ်ပြီး `index.json`၊ `index.json.asc` နှင့်
  **public** key သာ တင်ရမည်။
- Serve လုပ်မည့် byte အတိအကျကို sign လုပ်ပါ။ Sign ပြီးနောက်
  `index.json` ကို ပြန် serialize လုပ်ခြင်း၊ pretty-print လုပ်ခြင်း၊
  line-ending ပြောင်းခြင်း မလုပ်ရ; byte တစ်လုံး ပြောင်းလျှင် signature
  ပျက်ပြီး ပြန် sign လုပ်ရမည်။
- `index.json` နှင့် `index.json.asc` ကို **commit တစ်ခုတည်း**တွင်
  တင်ရမည်။ ပြန် sign မလုပ်ဘဲ index ပြောင်းသော commit သည်
  `--require-signature` သုံးသူများအတွက် registry ပျက်ခြင်းဖြစ်သည်။
- Key holder က 40-hex fingerprint အပြည့်ကို သီးခြားအတည်မပြုမချင်း
  binary၊ docs၊ release note ထဲ fingerprint မထည့်ရ။ Test fixture
  ထဲရှိ fingerprint သည် အတည်ပြုပြီး maintainer fingerprint မဟုတ်ပါ။

## တစ်ကြိမ်တည်း ပြင်ဆင်ခြင်း (key holder အတည်ပြု)

1. Release များကို sign လုပ်သော key နှင့် registry index အတွက်
   ထို key ပဲ သုံးမလား၊ သီးခြား subkey/key သုံးမလား ဆုံးဖြတ်မှတ်တမ်းတင်ပါ။
   မယူဆပါနှင့်။
2. 40-hex fingerprint အပြည့်ကို သီးခြားအတည်ပြုပြီး အောက်ပါ
   "Pinning" နေရာများတွင် `<CONFIRMED_FINGERPRINT>` အဖြစ် မှတ်ပါ။
   Expiry နှင့် revocation အခြေအနေကို အရင်စစ်ပါ:
   `gpg --list-keys --with-fingerprint <key-id>` (public စာရင်းသာ;
   secret material export/ကူးထည့် မလုပ်ရ)။
3. Public key ကို တင်ရန် export လုပ်ပါ:
   `gpg --armor --export <CONFIRMED_FINGERPRINT> > zepa-registry-signing-key.asc`
   ပြီးလျှင် registry repo တွင် တင်ပြီး docs site မှ link ချိတ်ပါ။
   CLI verifier မရောက်မီ user များ ကိုယ်တိုင် verify လုပ်နိုင်ရန် ဖြစ်သည်။

## Sign လုပ်ပြီး တင်ခြင်း (index ပြောင်းတိုင်း)

```sh
# 1. Serve လုပ်မည့်အတိုင်း index ကို တည်ဆောက်/refresh လုပ်ပါ။
# 2. Commit message / release note အတွက် checksum မှတ်ပါ။
sha256sum index.json

# 3. ထို byte အတိအကျအပေါ် detached armored signature ထုတ်ပါ။
gpg --armor --detach-sign \
  --local-user <CONFIRMED_FINGERPRINT> \
  --output index.json.asc index.json

# 4. Public key သာရှိသော clean keyring တွင် verify လုပ်ပါ။
export GNUPGHOME="$(mktemp -d)"; chmod 700 "$GNUPGHOME"
gpg --import zepa-registry-signing-key.asc
gpg --status-fd=1 --verify index.json.asc index.json
# VALIDSIG line ၏ fingerprint သည် <CONFIRMED_FINGERPRINT> အတိအကျ
# ဖြစ်ရမည်။ Signer လွဲခြင်း၊ expired/revoked warning၊ VALIDSIG မရှိခြင်းတို့
# ရှိလျှင် တင်ခြင်း ရပ်ပါ။
unset GNUPGHOME

# 5. Negative test: byte တစ်လုံး ပြောင်းလျှင် verify fail ဖြစ်ရမည်။
cp index.json /tmp/index-tampered.json && printf ' ' >> /tmp/index-tampered.json
gpg --verify index.json.asc /tmp/index-tampered.json   # FAIL ဖြစ်ရမည်

# 6. index.json + index.json.asc အတူတူ commit လုပ်၊ push လုပ်ပြီး
#    live Pages URL မှ နှစ်ခုလုံး ပြန်ယူ၍ အဆင့် 4 ကို served byte
#    များအပေါ် ထပ်လုပ်ပါ (Pages/CDN က byte မပြောင်းကြောင်း စစ်ရန်)။
```

## Registry-repo CI gate (ပထမ signature နှင့်အတူ ထည့်ပါ)

`zepa-packages` validate workflow သည် အောက်ပါတို့တွင် fail ဖြစ်ရမည်:

- `index.json` ပြောင်းပြီး `index.json.asc` က တင်ထားသော public key
  ဖြင့် verify မအောင်ခြင်း;
- `VALIDSIG` fingerprint သည် `<CONFIRMED_FINGERPRINT>` မဟုတ်ခြင်း;
- `index.json.asc` မရှိခြင်း၊ armor malformed ဖြစ်ခြင်း၊ အရွယ်လွန်ခြင်း
  (CLI ကလည်း malformed armor ကို fail closed လုပ်ပြီးဖြစ်သည်)။

CI တွင် public key သာ ရှိရမည်။ CI verify မအောင်လျှင် index အပြောင်း
merge မလုပ်ရ။

## Pinning နှင့် rollout အစီအစဉ်

1. **အရင် sign လုပ်ပါ။** CLI က `unverified` warning ပြနေစဉ်ပင်
   `index.json.asc` + public key တင်ပါ။ Checksum-only user များ
   မထိခိုက်ဘဲ malformed armor က fail closed ဖြစ်ပြီးဖြစ်သည်။
2. **Pin ကို စာတမ်းတင်ပါ။** အတည်ပြုပြီးလျှင်
   `<CONFIRMED_FINGERPRINT>` ကို ဤ runbook၊ signing docs (EN/MM)၊
   docs site၊ registry repo README တို့တွင် တင်ပြီး user များကို
   `ZEPA_REGISTRY_SIGNING_FINGERPRINT=<CONFIRMED_FINGERPRINT>`
   သတ်မှတ်နိုင်ကြောင်း ပြောပါ။ Verifier မရောက်မချင်း CLI က pin ကို
   unchecked ဟု ပြကြောင်း ရှင်းရှင်းပြောပါ။
3. **Verifier release။** Owner dependency review (crate ရွေးချယ်မှု၊
   maintenance/audit မှတ်တမ်း၊ binary size၊ MSRV၊ license) ပြီးမှသာ
   OpenPGP verifier ကို ရှိပြီးသား `IndexSignatureVerifier` seam
   နောက်တွင် ထည့်ပါ။ `verified` ဟု မဆိုမီ fixture test လိုသည်:
   throwaway test key signature မှန်ခြင်း၊ index tamper လုပ်ခြင်း၊
   pin နှင့် key လွဲခြင်း၊ expired key၊ revoked key၊ malformed armor
   (ရှိပြီး)၊ subkey ဖြင့် sign လုပ်ခြင်း (pin က verifier ပြသော
   primary fingerprint နှင့် တိုက်သည် — ဆုံးဖြတ်ပြီး စာတမ်းတင်ပါ)။
4. **Pin ကို binary ထဲ ထည့်ပါ** — ပထမဆုံး verify လုပ်သော release
   နှင့်အတူ ထည့်မှ `verified` ဆိုသည်မှာ "pinned maintainer key ဖြင့်
   sign လုပ်ထားသည်" ဟု အဓိပ္ပာယ်ရပြီး "မည်သူ sign လုပ်လုပ်" မဟုတ်ပါ။
5. **Fail-closed default** ကို verify-with-warning release cycle
   တစ်ခု အပြင်တွင် သုံးပြီးမှသာ လုပ်ပြီး release note + Discussion
   တွင် ကြိုကြေညာပါ။ ထိုမတိုင်မီ `--require-signature` /
   `ZEPA_REGISTRY_REQUIRE_SIGNATURE=1` က opt-in ဖြစ်သည်။

## Rotation နှင့် revocation

- စီစဉ်ထားသော rotation: public key နှင့် fingerprint အသစ်ကို အဟောင်း
  နှင့်အတူ တင်၊ key အသစ်ဖြင့် sign လုပ်၊ fingerprint နှစ်ခုလုံးကို
  release cycle တစ်ခုစာ စာတမ်းတင်၊ ပြီးမှ အဟောင်းကို ဖယ်ပါ။ CLI pin
  သည် လက်ရှိတွင် fingerprint တစ်ခုတည်းဖြစ်သဖြင့် binary ထဲ overlap
  လိုလျှင် pin-allowlist အပြောင်း အရင်လိုသည် — incident အတွင်း
  လက်တန်း မလုပ်ရ။
- Compromise သံသယ: key ကို revoke လုပ်၊ revocation တင်၊
  `index.json.asc` ဖယ်/အစားထိုး၊ signed index အသစ်နှင့် pin အသစ်ပါသော
  CLI release မထွက်မချင်း index ကို checksum-only ဟု သတ်မှတ်ရန်
  (သို့မဟုတ် registry မသုံးရန်) user များကို ပြောပါ။ Key အသစ်ဖြင့်
  တိတ်တဆိတ် ပြန် sign လုပ်ပြီး trust root အတူတူဟု မဆိုရ။
- Expiry: key expiry ကို ပြက္ခဒိန်မှတ်ထားပါ။ Expired key သည်
  verification fail ဖြစ်ရမည်ဖြစ်သဖြင့် မကုန်မီ renew/အစားထိုးပါ။

## "ပြီး" ဆိုသည်မှာ

- Live `index.json.asc` သည် served `index.json` အပေါ် public-key-only
  clean keyring တွင် verify အောင်ပြီး `VALIDSIG` =
  `<CONFIRMED_FINGERPRINT>` (အတည်ပြုတန်ဖိုးဖြင့် အစားထိုးပြီး) ဖြစ်သည်။
- Registry CI က index အပြောင်းတိုင်းတွင် ထိုစစ်ဆေးမှုကို enforce လုပ်သည်။
- Docs (EN/MM)၊ docs site၊ registry README တို့တွင် fingerprint
  အတူတူပြသည်; verifier release ထွက်ပြီးနောက် မည်သည့် surface ကမှ
  "signing pending" မဆိုတော့ဘဲ၊ မထွက်မီ မည်သည့် surface ကမှ
  "verified" မဆိုပါ။
