// SPDX-License-Identifier: MIT
pragma solidity ^0.8.17;

import {WrappedERC20} from "./WrappedERC20.sol";

/// @title Wrapped CTC (WCTC)
/// @notice 1 WCTC = 1 CTC (18 decimals)
contract WCTC is WrappedERC20 {
    constructor(address _bridge) WrappedERC20(_bridge, "Wrapped CTC", "WCTC", 18) {}
}
