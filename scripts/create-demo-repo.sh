#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TEMPLATE="$ROOT/samples/ecommerce-template"
DEMO="$ROOT/demo-repo"

rm -rf "$DEMO"
cp -R "$TEMPLATE" "$DEMO"
cd "$DEMO"

git init
git config user.name "ImpactReview Demo"
git config user.email "demo@impactreview.local"
git add .
git commit -m "BASE: calculateFee returns reais"

cat > src/main/java/com/example/ShippingService.java << 'EOF'
package com.example;

public class ShippingService {
    public int calculateFee(double weightKg, double distanceKm) {
        return (int) (((weightKg * 1.5) + (distanceKm * 0.1)) * 100);
    }
}
EOF

git add .
git commit -m "HEAD: calculateFee returns cents and callers stay unchanged"

echo "BASE $(git rev-parse HEAD~1)"
echo "HEAD $(git rev-parse HEAD)"
echo
echo "java -jar target/impact-review.jar review --repo \"$DEMO\" --base HEAD~1 --head HEAD --mode both --depth 1 --dry-run"
