import { forwardRef, type ButtonHTMLAttributes } from 'react';
import styled, { css } from 'styled-components';

export type ButtonVariant = 'primary' | 'secondary' | 'danger';
export type ButtonSize = 'sm' | 'md';

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

/** Neo-brutalist button: hard border, offset shadow, lifts on hover, presses on click. */
const StyledButton = styled.button<{ $variant: ButtonVariant; $size: ButtonSize }>`
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  font-family: ${({ theme }) => theme.fonts.display};
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  border: ${({ theme }) => theme.borders.default};
  border-radius: 0;
  box-shadow: ${({ theme }) => theme.shadows.sm};
  transition: transform 0.1s, box-shadow 0.1s, background 0.1s;
  white-space: nowrap;

  ${({ $size }) =>
    $size === 'sm'
      ? css`
          font-size: 11px;
          padding: 5px 10px;
        `
      : css`
          font-size: 13px;
          padding: 9px 18px;
        `}

  ${({ $variant, theme }) =>
    $variant === 'primary'
      ? css`
          background: ${theme.colors.accent};
          color: #ffffff;
        `
      : $variant === 'danger'
        ? css`
            background: ${theme.colors.danger};
            color: #ffffff;
          `
        : css`
            background: ${theme.colors.white};
            color: ${theme.colors.text};
          `}

  &:hover:not(:disabled) {
    transform: translate(-1px, -1px);
    box-shadow: 3px 3px 0 0 ${({ theme }) => theme.colors.border};
  }

  &:active:not(:disabled) {
    transform: translate(2px, 2px);
    box-shadow: none;
  }

  &:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  svg {
    flex-shrink: 0;
  }
`;

const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ variant = 'secondary', size = 'md', type = 'button', ...rest }, ref) => (
    <StyledButton ref={ref} type={type} $variant={variant} $size={size} {...rest} />
  ),
);
Button.displayName = 'Button';

export default Button;
