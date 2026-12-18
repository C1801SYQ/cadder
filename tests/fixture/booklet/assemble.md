# Put the cover on

The sled is grey here; the cover and its screws go in from above.

```{cadder:render} sled
:ghost: sled
:explode: {cover: [0, 0, 20], "screw_{0,1}": [0, 0, 40]}
:view: 62 0 30
```

:::{note}
Do not over-tighten the screws.
:::

---

## Check the side

Hold the gauge against the side without the tab, then take it away.

::::{container} row

```{cadder:render} sled
:show: sled, cover
:place: gauge.face on sled.side_right
:lift: 15
:width: 88
:height: 70
```

```{cadder:render} sled
:show: sled, cover
:place: gauge.face on sled.side_right
:width: 88
:height: 70
```

::::
