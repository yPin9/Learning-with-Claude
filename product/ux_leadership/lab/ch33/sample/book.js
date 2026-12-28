// 範例程式：flag 散在程式裡的樣子（給 lint_flags.mjs 掃，不會執行）
if (flag("booking-form-v2") === "v2") renderShortForm(); else renderLongForm();
if (flag("exp-capacity-hint") === "on") showCapacity();
if (flag("ops-live-slots") === "on") loadSlots();
if (flag("christmas-banner") === "on") showBanner();
