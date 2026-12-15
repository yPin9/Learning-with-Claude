```json
{
  "verdict": "REFUTED",
  "counterexamples": [
    {
      "total": 2,
      "currency": "USD",
      "weights": [1, 1, 1, 1],
      "claimed_output": [0, 0, 0, 2],
      "violated_clause": 2,
      "ran_it": true
    },
    {
      "total": -2,
      "currency": "USD",
      "weights": [1, 1, 1, 1],
      "claimed_output": [0, 0, 0, -2],
      "violated_clause": 3,
      "ran_it": true
    },
    {
      "total": 36028797018963972,
      "currency": "USD",
      "weights": [1, 1],
      "claimed_output": [18014398509481984, 18014398509481988],
      "violated_clause": 2,
      "ran_it": true
    }
  ]
}
```