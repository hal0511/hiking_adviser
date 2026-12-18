/*
    天気を取りに行く対象の山一覧
    - name は UNIQUE なので1山1行。ダッシュボードから追加された山も含む
    - 学習版は insert-only だったので ROW_NUMBER() で最新行を選んでいたが、
      こちらは upsert なのでそのまま全行でok
*/
SELECT
    name,
    latitude,
    longitude,
    elevation
FROM
    raw.mountains
ORDER BY
    id;
