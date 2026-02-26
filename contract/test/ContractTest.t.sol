// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

import "forge-std/Test.sol";
import "forge-std/console.sol";

// Interfaces for the contracts (since they're in older Solidity versions)
interface IWCTC {
    function name() external view returns (string memory);
    function symbol() external view returns (string memory);
    function decimals() external view returns (uint8);
    function totalSupply() external view returns (uint256);
    function balanceOf(address) external view returns (uint256);
    function allowance(address, address) external view returns (uint256);
    function deposit() external payable;
    function withdraw(uint256 wad) external;
    function transfer(address dst, uint256 wad) external returns (bool);
    function approve(address guy, uint256 wad) external returns (bool);
    function transferFrom(address src, address dst, uint256 wad) external returns (bool);
}

interface IUSDC {
    function name() external view returns (string memory);
    function symbol() external view returns (string memory);
    function decimals() external view returns (uint8);
    function totalSupply() external view returns (uint256);
    function balanceOf(address) external view returns (uint256);
    function native_denom() external view returns (string memory);
    function mint(address guy, uint256 wad) external;
    function burn(address guy, uint256 wad) external;
    function transfer(address dst, uint256 wad) external returns (bool);
    function approve(address guy, uint256 wad) external returns (bool);
    function transferFrom(address src, address dst, uint256 wad) external returns (bool);
    function setName(string memory name_) external;
}

interface IVVSFactory {
    function getPair(address tokenA, address tokenB) external view returns (address);
    function createPair(address tokenA, address tokenB) external returns (address);
    function allPairsLength() external view returns (uint256);
}

interface ICreditcoinVVSRouter {
    function factory() external view returns (address);
    function WCTC() external view returns (address);
    function addLiquidityCTC(
        address token,
        uint amountTokenDesired,
        uint amountTokenMin,
        uint amountCTCMin,
        address to,
        uint deadline
    ) external payable returns (uint amountToken, uint amountCTC, uint liquidity);
    function getAmountsOut(uint amountIn, address[] calldata path) external view returns (uint[] memory amounts);
}

contract ContractTest is Test {
    IWCTC public wctc;
    IUSDC public usdc;
    IVVSFactory public factory;
    ICreditcoinVVSRouter public router;
    address public addr1;
    address public addr2;

    function setUp() public {
        console.log("\n========================================");
        console.log("Setting up test environment...");
        console.log("========================================\n");

        addr1 = vm.addr(1);
        addr2 = vm.addr(2);

        // Give test addresses some ETH
        vm.deal(addr1, 100 ether);
        vm.deal(addr2, 100 ether);

        // Deploy WCTC
        bytes memory wctcCode = vm.getCode("WCTC.sol:WCTC");
        address wctcAddr;
        assembly {
            wctcAddr := create(0, add(wctcCode, 0x20), mload(wctcCode))
        }
        wctc = IWCTC(wctcAddr);
        console.log("WCTC deployed:", wctcAddr);

        // Deploy USDC
        bytes memory usdcCode = vm.getCode("USDC.sol:CreditcoinCRC20");
        address usdcAddr;
        assembly {
            usdcAddr := create(0, add(usdcCode, 0x20), mload(usdcCode))
        }
        usdc = IUSDC(usdcAddr);
        console.log("USDC deployed:", usdcAddr);

        // Deploy VVS Factory
        bytes memory factoryArgs = abi.encode(addr1);
        bytes memory factoryBytecode = abi.encodePacked(factoryArgs);
        address factoryAddr;
        assembly {
            factoryAddr := create(0, add(factoryBytecode, 0x20), mload(factoryBytecode))
        }
        factory = IVVSFactory(factoryAddr);

        // Deploy Creditcoin VVS Router
        bytes memory routerArgs = abi.encode(factoryAddr, wctcAddr);
        bytes memory routerBytecode = abi.encodePacked(routerArgs);
        address routerAddr;
        assembly {
            routerAddr := create(0, add(routerBytecode, 0x20), mload(routerBytecode))
        }
        router = ICreditcoinVVSRouter(routerAddr);
        console.log("Creditcoin VVS Router deployed:", routerAddr);
    }
    // ========================
    // USDC Tests
    // ========================
    
    function test_USDC_InitialProperties() public view {
        console.log("Testing USDC initial properties...");
        assertEq(usdc.name(), "USD Coin");
        assertEq(usdc.symbol(), "ibc/usdc");
        assertEq(usdc.decimals(), 6);
        assertEq(usdc.totalSupply(), 0);
        console.log("  PASS: Initial properties correct");
    }

    function test_USDC_Mint() public {
                console.log("WCTC:        ", address(wctc));
        uint256 mintAmount = 1000 * 10**6; // 1000 USDC
        
        usdc.mint(addr1, mintAmount);
        
        assertEq(usdc.balanceOf(addr1), mintAmount);
        assertEq(usdc.totalSupply(), mintAmount);
        console.log("  PASS: Mint successful");
    }

    function test_USDC_Transfer() public {
        console.log("Testing USDC transfer...");
        uint256 mintAmount = 1000 * 10**6;
        uint256 transferAmount = 100 * 10**6;
        
        usdc.mint(addr1, mintAmount);
        
        vm.prank(addr1);
        usdc.transfer(addr2, transferAmount);
        
        assertEq(usdc.balanceOf(addr1), 900 * 10**6);
        assertEq(usdc.balanceOf(addr2), transferAmount);
        console.log("  PASS: Transfer successful");
    }

    function test_USDC_ApproveAndTransferFrom() public {
        console.log("Testing USDC approve and transferFrom...");
        uint256 mintAmount = 1000 * 10**6;
        uint256 approveAmount = 50 * 10**6;
        
        usdc.mint(addr1, mintAmount);
        
        vm.prank(addr1);
        usdc.approve(addr2, approveAmount);
        
        vm.prank(addr2);
        usdc.transferFrom(addr1, addr2, approveAmount);
        
        assertEq(usdc.balanceOf(addr1), 950 * 10**6);
        assertEq(usdc.balanceOf(addr2), approveAmount);
        console.log("  PASS: Approve and transferFrom successful");
    }







    // ========================
    // VVS Router Tests
    // ========================
    
    function test_VVSRouter_Configuration() public view {
        console.log("Testing Creditcoin VVS Router configuration...");
        assertEq(router.factory(), address(factory));
        assertEq(router.WCTC(), address(wctc));
        console.log("  PASS: Router configuration correct");
    }

    function test_VVSRouter_AddLiquidityCTC() public {
        console.log("Testing Creditcoin VVS Router add liquidity CTC...");
        uint256 usdcAmount = 1000 * 10**6;
        uint256 ctcAmount = 1 ether;

        // Mint USDC
        usdc.mint(address(this), usdcAmount);

        // Approve router
        usdc.approve(address(router), usdcAmount);

        // Create pair
        factory.createPair(address(usdc), address(wctc));

        // Add liquidity
        uint256 deadline = block.timestamp + 3600;
        router.addLiquidityCTC{value: ctcAmount}(
            address(usdc),
            usdcAmount,
            0,
            0,
            address(this),
            deadline
        );

        address pair = factory.getPair(address(usdc), address(wctc));
        assertTrue(pair != address(0));
        console.log("  PASS: Liquidity added successfully");
    }

    // ========================
    // Integration Tests
    // ========================
    
    function test_Integration_FullWorkflow() public {
        console.log("Testing full integration workflow...");
        
        // Verify all contracts connected
        assertEq(router.factory(), address(factory));
        assertEq(router.WCTC(), address(wctc));
        
        // Deposit WCTC
        vm.prank(addr1);
        wctc.deposit{value: 5 ether}();
        
        // Approve router
        vm.prank(addr1);
        wctc.approve(address(router), 5 ether);
        
        assertEq(wctc.allowance(addr1, address(router)), 5 ether);
        console.log("  PASS: Integration workflow successful");
    }

    function test_DisplayDeploymentAddresses() public view {
        console.log("\n============================================================");
        console.log("DEPLOYMENT ADDRESSES");
        console.log("============================================================");
        console.log("WCTC:        ", address(wctc));
        console.log("USDC:        ", address(usdc));
        console.log("VVS Factory: ", address(factory));
        console.log("VVS Router:  ", address(router));
        console.log("============================================================\n");
    }

    // Fallback to receive CTC
    receive() external payable {}
}
