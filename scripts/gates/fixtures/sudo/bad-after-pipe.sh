#!/usr/bin/env bash
# Example for test-gates: check-sudo must fail (after a pipe).
echo x | sudo tee /dev/null
