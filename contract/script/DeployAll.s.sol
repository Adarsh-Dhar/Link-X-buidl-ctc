// SPDX-License-Identifier: MIT
pragma solidity ^0.8.13;

import "forge-std/Script.sol";
import { VVSFactory } from "../src/VVSFactory.sol";
import { CreditcoinVVSRouter } from "../src/VVSRouter.sol";
import { TestCTC } from "../src/TestCTC.sol";
import { USDC } from "../src/USDC.sol";

contract DeployAll is Script {
    function run() external {
        vm.startBroadcast();

        // Deploy TestCTC (mintable test token)
        TestCTC tctc = new TestCTC();

        // Deploy USDC (example ERC20)
        USDC usdc = new USDC(msg.sender);

        // Deploy VVSFactory
        VVSFactory factory = new VVSFactory(msg.sender);

        // Deploy VVSRouter with TestCTC
        CreditcoinVVSRouter router = new CreditcoinVVSRouter(address(factory), address(tctc));

        // Log all deployed addresses
        console.log("--- Deployed Contract Addresses ---");
        console.log("TestCTC:", address(tctc));
        console.log("USDC:", address(usdc));
        console.log("VVSFactory:", address(factory));
        console.log("VVSRouter:", address(router));
        console.log("-----------------------------------");

        vm.stopBroadcast();
    }
}
