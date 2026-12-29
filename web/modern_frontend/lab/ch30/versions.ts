export const BEFORE = ["ch15/app", "ch16/app", "ch17/app", "ch18/app", "ch21/app", "ch22/app", "ch25/app", "ch27/app", "ch29/app"];
/** 只靠瀏覽器內建重連的 ch17 版，和本章的版本。 */
export const VERSIONS = [["ch17/app", BEFORE], ["ch30/app", [...BEFORE, "ch30/app"]]] as const;
