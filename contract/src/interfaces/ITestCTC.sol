// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

interface ITestCTC {
    function mint(address to, uint256 amount) external;
    function balanceOf(address account) external view returns (uint256);
    function decimals() external view returns (uint8);
    function owner() external view returns (address);
}
