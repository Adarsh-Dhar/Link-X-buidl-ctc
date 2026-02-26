# Creditcoin 3.0 Foundry Deployment Makefile

RPC_URL=https://rpc.cc3-testnet.creditcoin.network
EVM_VERSION=london
DEPLOY_SCRIPT=script/DeployAll.s.sol

.PHONY: clean build deploy

clean:
	rm -rf out cache
	forge clean

build:
	forge build --evm-version $(EVM_VERSION)

deploy:
	forge script $(DEPLOY_SCRIPT) \
		--rpc-url $(RPC_URL) \
		--broadcast \
		--legacy \
		--evm-version $(EVM_VERSION) \
		-vvvv

# Usage:
# make clean build deploy
# Or just: make deploy (will build if needed)
