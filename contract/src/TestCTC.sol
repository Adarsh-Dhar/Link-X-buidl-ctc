// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/access/Ownable.sol";

contract TestCTC is ERC20, Ownable {
    constructor() ERC20("Test Creditcoin", "TCTC") Ownable(msg.sender) {}

    // Public mint function for hackathon/testing
    function mint(address to, uint256 amount) public {
        _mint(to, amount);
    }
    
    // Optional: Allow the contract to receive native CTC and auto-mint
    receive() external payable {
        _mint(msg.sender, msg.value);
    }
}
