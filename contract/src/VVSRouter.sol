// SPDX-License-Identifier: MIT
pragma solidity ^0.8.13;

import { IVVSRouter02 } from "./interfaces/IVVSRouter02.sol";
import { IVVSFactory } from "./interfaces/IVVSFactory.sol";
import { IVVSPair } from "./interfaces/IVVSPair.sol";
import { IERC20 } from "./interfaces/IERC20.sol";
import { ITestCTC } from "./interfaces/ITestCTC.sol";
import { VVSLibrary } from "./libraries/VVSLibrary.sol";
import { TransferHelper } from "./libraries/TransferHelper.sol";


contract CreditcoinVVSRouter is IVVSRouter02 {
            function swapExactTokensForTokens(
                uint amountIn,
                uint amountOutMin,
                address[] calldata path,
                address to,
                uint deadline
            ) external override ensure(deadline) returns (uint[] memory amounts) {
                amounts = VVSLibrary.getAmountsOut(_factory, amountIn, path);
                require(amounts[amounts.length - 1] >= amountOutMin, 'VVSRouter: INSUFFICIENT_OUTPUT_AMOUNT');
                TransferHelper.safeTransferFrom(
                    path[0], msg.sender, VVSLibrary.pairFor(_factory, path[0], path[1]), amounts[0]
                );
                _swap(amounts, path, to);
            }

            function swapTokensForExactTokens(
                uint amountOut,
                uint amountInMax,
                address[] calldata path,
                address to,
                uint deadline
            ) external override ensure(deadline) returns (uint[] memory amounts) {
                amounts = VVSLibrary.getAmountsIn(_factory, amountOut, path);
                require(amounts[0] <= amountInMax, 'VVSRouter: EXCESSIVE_INPUT_AMOUNT');
                TransferHelper.safeTransferFrom(
                    path[0], msg.sender, VVSLibrary.pairFor(_factory, path[0], path[1]), amounts[0]
                );
                _swap(amounts, path, to);
            }
        // Minimal _swap implementation for basic swaps
        function _swap(uint[] memory amounts, address[] memory path, address _to) internal virtual {
            for (uint i; i < path.length - 1; i++) {
                (address input, address output) = (path[i], path[i + 1]);
                (address token0,) = VVSLibrary.sortTokens(input, output);
                uint amountOut = amounts[i + 1];
                (uint amount0Out, uint amount1Out) = input == token0 ? (uint(0), amountOut) : (amountOut, uint(0));
                address to = i < path.length - 2 ? VVSLibrary.pairFor(_factory, output, path[i + 2]) : _to;
                IVVSPair(VVSLibrary.pairFor(_factory, input, output)).swap(
                    amount0Out, amount1Out, to, new bytes(0)
                );
            }
        }
    address immutable _factory;
    address immutable _TCTC;

    function TCTC() public view returns (address) {
        return _TCTC;
    }

    modifier ensure(uint deadline) {
        require(deadline >= block.timestamp, 'VVSRouter: EXPIRED');
        _;
    }

    constructor(address factory__, address TCTC__) {
        _factory = factory__;
        _TCTC = TCTC__;
    }

    function factory() external view returns (address) {
        return _factory;
    }

    function removeLiquidityETHSupportingFeeOnTransferTokens(
        address,
        uint,
        uint,
        uint,
        address,
        uint
    ) external pure returns (uint) {
        revert("ETH not supported, use CTC");
    }

    receive() external payable {
        // Optionally handle native CTC receipt
    }

    // **** ADD LIQUIDITY ****
    function addLiquidity(
        address tokenA,
        address tokenB,
        uint amountADesired,
        uint amountBDesired,
        uint amountAMin,
        uint amountBMin,
        address to,
        uint deadline
    ) external virtual ensure(deadline) returns (uint amountA, uint amountB, uint liquidity) {
        (amountA, amountB) = _addLiquidity(tokenA, tokenB, amountADesired, amountBDesired, amountAMin, amountBMin);
        address pair = VVSLibrary.pairFor(_factory, tokenA, tokenB);
        TransferHelper.safeTransferFrom(tokenA, msg.sender, pair, amountA);
        TransferHelper.safeTransferFrom(tokenB, msg.sender, pair, amountB);
        liquidity = IVVSPair(pair).mint(to);
    }

    function _addLiquidity(
        address tokenA,
        address tokenB,
        uint amountADesired,
        uint amountBDesired,
        uint amountAMin,
        uint amountBMin
    ) internal virtual returns (uint amountA, uint amountB) {
        if (IVVSFactory(_factory).getPair(tokenA, tokenB) == address(0)) {
            IVVSFactory(_factory).createPair(tokenA, tokenB);
        }
        (uint reserveA, uint reserveB) = VVSLibrary.getReserves(_factory, tokenA, tokenB);
        if (reserveA == 0 && reserveB == 0) {
            (amountA, amountB) = (amountADesired, amountBDesired);
        } else {
            uint amountBOptimal = VVSLibrary.quote(amountADesired, reserveA, reserveB);
            if (amountBOptimal <= amountBDesired) {
                require(amountBOptimal >= amountBMin, 'VVSRouter: INSUFFICIENT_B_AMOUNT');
                (amountA, amountB) = (amountADesired, amountBOptimal);
            } else {
                uint amountAOptimal = VVSLibrary.quote(amountBDesired, reserveB, reserveA);
                assert(amountAOptimal <= amountADesired);
                require(amountAOptimal >= amountAMin, 'VVSRouter: INSUFFICIENT_A_AMOUNT');
                (amountA, amountB) = (amountAOptimal, amountBDesired);
            }
        }
    }

    function addLiquidityCTC(
        address token,
        uint amountTokenDesired,
        uint amountTokenMin,
        uint amountCTCMin,
        address to,
        uint deadline
    ) external virtual payable ensure(deadline) returns (uint amountToken, uint amountCTC, uint liquidity) {
        (amountToken, amountCTC) = _addLiquidity(
            token,
            _TCTC,
            amountTokenDesired,
            msg.value,
            amountTokenMin,
            amountCTCMin
        );
        address pair = VVSLibrary.pairFor(_factory, token, _TCTC);
        TransferHelper.safeTransferFrom(token, msg.sender, pair, amountToken);
        ITestCTC(_TCTC).mint(msg.sender, amountCTC);
        assert(IERC20(_TCTC).transfer(pair, amountCTC));
        liquidity = IVVSPair(pair).mint(to);
        if (msg.value > amountCTC) TransferHelper.safeTransferETH(msg.sender, msg.value - amountCTC);
    }

    function swapExactCTCForTokens(uint amountOutMin, address[] calldata path, address to, uint deadline)
        external
        virtual
        payable
        ensure(deadline)
        returns (uint[] memory amounts)
    {
        require(path[0] == _TCTC, 'VVSRouter: INVALID_PATH');
        amounts = VVSLibrary.getAmountsOut(_factory, msg.value, path);
        require(amounts[amounts.length - 1] >= amountOutMin, 'VVSRouter: INSUFFICIENT_OUTPUT_AMOUNT');
        ITestCTC(_TCTC).mint(msg.sender, amounts[0]);
        assert(IERC20(_TCTC).transfer(VVSLibrary.pairFor(_factory, path[0], path[1]), amounts[0]));
        _swap(amounts, path, to);
    }

    // Removed swapTokensForExactCTC as TestCTC does not wrap/unwrap

    // Removed swapExactTokensForCTC as TestCTC does not wrap/unwrap

    // Removed swapCTCForExactTokens as TestCTC does not wrap/unwrap

    function _swapSupportingFeeOnTransferTokens(address[] memory path, address _to) internal virtual {
        for (uint i; i < path.length - 1; i++) {
            (address input, address output) = (path[i], path[i + 1]);
            (address token0,) = VVSLibrary.sortTokens(input, output);
            IVVSPair pair = IVVSPair(VVSLibrary.pairFor(_factory, input, output));
            uint amountInput;
            uint amountOutput;
            {
                (uint reserve0, uint reserve1,) = pair.getReserves();
                (uint reserveInput, uint reserveOutput) = input == token0 ? (reserve0, reserve1) : (reserve1, reserve0);
                amountInput = IERC20(input).balanceOf(address(pair)) - reserveInput;
                amountOutput = VVSLibrary.getAmountOut(amountInput, reserveInput, reserveOutput);
            }
            (uint amount0Out, uint amount1Out) = input == token0 ? (uint(0), amountOutput) : (amountOutput, uint(0));
            address to = i < path.length - 2 ? VVSLibrary.pairFor(_factory, output, path[i + 2]) : _to;
            pair.swap(amount0Out, amount1Out, to, new bytes(0));
        }
    }

    function swapExactTokensForTokensSupportingFeeOnTransferTokens(
        uint amountIn,
        uint amountOutMin,
        address[] calldata path,
        address to,
        uint deadline
    ) external virtual ensure(deadline) {
        TransferHelper.safeTransferFrom(
            path[0], msg.sender, VVSLibrary.pairFor(_factory, path[0], path[1]), amountIn
        );
        uint balanceBefore = IERC20(path[path.length - 1]).balanceOf(to);
        _swapSupportingFeeOnTransferTokens(path, to);
        require(
            IERC20(path[path.length - 1]).balanceOf(to) - balanceBefore >= amountOutMin,
            'VVSRouter: INSUFFICIENT_OUTPUT_AMOUNT'
        );
    }

    // Removed swapExactCTCForTokensSupportingFeeOnTransferTokens as TestCTC does not wrap/unwrap

    // Removed swapExactTokensForCTCSupportingFeeOnTransferTokens as TestCTC does not wrap/unwrap

    // **** LIBRARY FUNCTIONS ****
    function quote(uint amountA, uint reserveA, uint reserveB) public pure virtual returns (uint amountB) {
        return VVSLibrary.quote(amountA, reserveA, reserveB);
    }

    function getAmountOut(uint amountIn, uint reserveIn, uint reserveOut)
        public
        pure
        virtual
        returns (uint amountOut)
    {
        return VVSLibrary.getAmountOut(amountIn, reserveIn, reserveOut);
    }

    function getAmountIn(uint amountOut, uint reserveIn, uint reserveOut)
        public
        pure
        virtual
        returns (uint amountIn)
    {
        return VVSLibrary.getAmountIn(amountOut, reserveIn, reserveOut);
    }

    function getAmountsOut(uint amountIn, address[] memory path)
        public
        view
        virtual
        returns (uint[] memory amounts)
    {
        return VVSLibrary.getAmountsOut(_factory, amountIn, path);
    }

    function getAmountsIn(uint amountOut, address[] memory path)
        public
        view
        virtual
        returns (uint[] memory amounts)
    {
        return VVSLibrary.getAmountsIn(_factory, amountOut, path);
    }
}