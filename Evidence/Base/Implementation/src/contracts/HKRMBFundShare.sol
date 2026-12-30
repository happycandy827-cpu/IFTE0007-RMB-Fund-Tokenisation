// SPDX-License-Identifier: MIT
pragma solidity 0.8.26;

import "@openzeppelin/contracts@5.0.2/token/ERC20/ERC20.sol";

interface IFundShareControllerBinding {
    function fundShare() external view returns (address);
    function bindingsReady() external view returns (bool);
}

/// @notice Academic simulation of fund units. Locked units remain in supply.
contract HKRMBFundShare is ERC20 {
    address public immutable bindingExecutor;
    address public controller;
    bool public everIssued;

    error Unauthorized();
    error InvalidController();
    error AlreadyBound();
    error BindingsNotReady();
    error InvestorTransferDisabled();
    error InvalidShares();

    event ControllerBound(address indexed controller);
    event FundUnitsIssued(address indexed holder, uint256 shares);
    event FundUnitsLocked(address indexed holder, uint256 shares);
    event FundUnitsReleased(address indexed holder, uint256 shares);
    event FundUnitsRedeemed(uint256 shares);

    constructor(address executor) ERC20("Academic HK RMB Fund Share", "HKRMBFS") {
        if (executor == address(0)) revert Unauthorized();
        bindingExecutor = executor;
    }

    function decimals() public pure override returns (uint8) { return 6; }

    function bindController(address candidate) external {
        if (msg.sender != bindingExecutor) revert Unauthorized();
        if (controller != address(0)) revert AlreadyBound();
        if (candidate == address(0) || candidate == address(this) || candidate.code.length == 0) {
            revert InvalidController();
        }
        try IFundShareControllerBinding(candidate).fundShare() returns (address shareAddress) {
            if (shareAddress != address(this)) revert InvalidController();
        } catch { revert InvalidController(); }
        controller = candidate;
        emit ControllerBound(candidate);
    }

    function issue(address holder, uint256 shares) external onlyReadyController {
        if (holder == address(0) || holder == controller || shares == 0) revert InvalidShares();
        everIssued = true;
        _mint(holder, shares);
        emit FundUnitsIssued(holder, shares);
    }

    function lock(address holder, uint256 shares) external onlyReadyController {
        if (holder == address(0) || shares == 0) revert InvalidShares();
        _update(holder, controller, shares);
        emit FundUnitsLocked(holder, shares);
    }

    function release(address holder, uint256 shares) external onlyReadyController {
        if (holder == address(0) || shares == 0) revert InvalidShares();
        _update(controller, holder, shares);
        emit FundUnitsReleased(holder, shares);
    }

    function burnEscrow(uint256 shares) external onlyReadyController {
        if (shares == 0) revert InvalidShares();
        _burn(controller, shares);
        emit FundUnitsRedeemed(shares);
    }

    function transfer(address, uint256) public pure override returns (bool) {
        revert InvestorTransferDisabled();
    }

    function transferFrom(address, address, uint256) public pure override returns (bool) {
        revert InvestorTransferDisabled();
    }

    function approve(address, uint256) public pure override returns (bool) {
        revert InvestorTransferDisabled();
    }

    modifier onlyReadyController() {
        if (msg.sender != controller) revert Unauthorized();
        try IFundShareControllerBinding(controller).bindingsReady() returns (bool ready) {
            if (!ready) revert BindingsNotReady();
        } catch { revert BindingsNotReady(); }
        _;
    }
}
